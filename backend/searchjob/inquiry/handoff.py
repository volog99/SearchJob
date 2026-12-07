"""Passaggio al capo nel browser visibile (spec §4.3, §10 scelta 3B).

Quando un sito blocca la lettura (anti-bot, CAPTCHA, muro di accesso, 403, 429), la pagina si apre in una finestra
visibile di Chromium (`launch_chromium(headed=True)`, come «Impara un sito»), in un contesto **nuovo e vuoto**:
nessun cookie, profilo o account del capo. Il capo risolve lui il controllo; l'automazione intanto **non tocca** la
pagina (nessun clic, tasto o script): ogni 2 s rilegge solo l'HTML e richiama `policy.blocked`. Quando il blocco
sparisce la lettura continua da sola nella stessa finestra (stesso ritmo e tetto di pagine), poi la finestra si
chiude. Dopo 3 minuti senza esito, o se il capo chiude la finestra: `bloccata` con il link e «Incolla il testo».
Un sito alla volta in attesa (`ONE_AT_A_TIME`); le altre fonti intanto vanno avanti nei loro thread.
Nessuno strumento di evasione: il controllo lo risolve solo il capo."""

import logging
import threading
from collections.abc import Callable
from contextlib import ExitStack
from types import SimpleNamespace
from typing import Any

from searchjob.inquiry.collectors.pages import EMPTY_CONTEXT, PAGE_TIMEOUT_MS, Outcome
from searchjob.inquiry.policy import HANDOFF_POLL_SECONDS, HANDOFF_SECONDS, blocked
from searchjob.inquiry.types import CollectContext, SourceStatus

log = logging.getLogger(__name__)

ONE_AT_A_TIME = threading.Lock()  # una sola finestra visibile in attesa del capo, in tutto il processo
QUEUE_SECONDS = 2 * HANDOFF_SECONDS  # attesa del turno: al massimo altri due siti prima di questo

WAITING = "Risolvi il controllo nella finestra del browser che si è aperta: poi la lettura riprende da sola"
PASTE = "apri il link o usa «Incolla il testo»"
TIMEOUT = f"nessun esito in 3 minuti: {PASTE}"
CLOSED = f"finestra chiusa prima dello sblocco: {PASTE}"
NO_WINDOW = f"il browser visibile non si è aperto: {PASTE}"
BUSY = f"un altro sito aspetta già il tuo controllo: {PASTE}"


def _quiet(step: Callable[[], Any]) -> None:
    try:
        step()
    except Exception:  # noqa: BLE001 - chiusura «best effort»: il capo può aver già chiuso la finestra
        log.debug("Finestra dell'indagine già chiusa", exc_info=True)


def open_window(ctx: CollectContext) -> tuple[Any, Callable[[], None]]:
    """Chromium visibile con lo stesso Playwright del Chromium nascosto del lavoro (Playwright sincrono non ne
    regge due nello stesso thread). Ritorna la pagina e la funzione che chiude tutto."""
    from searchjob.core.browser import in_use_scope, launch_chromium

    driver = SimpleNamespace(chromium=ctx.browser().browser_type)
    stack = ExitStack()
    stack.enter_context(in_use_scope())
    try:
        browser = launch_chromium(driver, headed=True)
        stack.callback(_quiet, browser.close)
        context = browser.new_context(**EMPTY_CONTEXT)
        stack.callback(_quiet, context.close)
        page = context.new_page()
        stack.callback(_quiet, page.close)
    except BaseException:
        stack.close()
        raise
    return page, stack.close


class Handoff:
    """La finestra visibile di un sito bloccato. Stessa interfaccia di `pages.BrowserReader` (`read`, `close`),
    così il raccoglitore continua la lettura qui dopo lo sblocco; `start` apre la finestra sulla pagina bloccata."""

    def __init__(self, ctx: CollectContext, *, site: str, link: str, reason: str) -> None:
        self.ctx, self.site, self.link, self.reason = ctx, site, link, reason
        self.until = 0.0
        self._page: Any = None
        self._close: Callable[[], None] | None = None
        self._held = self._announced = False

    def _blocked(self, url: str, why: str) -> Outcome:
        return Outcome("blocked", url, reason=f"{self.reason}; {why}" if self.reason else why)

    def start(self, url: str) -> Outcome:
        if not ONE_AT_A_TIME.acquire(timeout=QUEUE_SECONDS):
            return self._blocked(url, BUSY)
        self._held = True
        try:
            from searchjob.jobs import guard_requests

            self._page, self._close = open_window(self.ctx)
            guard_requests(self._page, url)  # anche il capo resta fuori dalla rete di casa
        except Exception:  # noqa: BLE001 - Chromium visibile assente o schermo non disponibile
            log.info("Indagine: finestra visibile non aperta per %s", self.site, exc_info=True)
            self.close()
            return self._blocked(url, NO_WINDOW)
        self.until = self.ctx.clock() + HANDOFF_SECONDS
        self._announced = True
        self.ctx.on_status(SourceStatus(site=self.site, status="attesa_capo", url=url, detail=WAITING))
        self.ctx.report(f"Aspetto il tuo controllo su {self.site}")
        self.ctx.limiter.wait(url)  # stesso ritmo: ≥ 5 s dall'ultima pagina di questo sito
        return self._visit(url)

    def read(self, url: str) -> Outcome:
        """Pagina successiva nella stessa finestra: tetto di pagine e ritmo del sito, entro l'attesa del capo."""
        if self._page is None:
            return Outcome("skipped", url, reason="tempo finito")
        with self.ctx.limiter.slot(url, self.until) as ok:
            if not ok:
                return Outcome("skipped", url, reason="tempo finito")
            return self._visit(url)

    def _visit(self, url: str) -> Outcome:
        try:
            self._page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
        except Exception:  # noqa: BLE001 - pagina lenta o in verifica: si aspetta lo stesso, rileggendo l'HTML
            log.debug("Indagine: caricamento lento nella finestra visibile", exc_info=True)
        return self._wait(url)

    def _closed(self) -> bool:
        try:
            return bool(self._page.is_closed())
        except Exception:  # noqa: BLE001 - browser chiuso dal capo
            return True

    def _html(self) -> str:
        try:
            return str(self._page.content() or "")
        except Exception:  # noqa: BLE001 - pagina in navigazione: si riprova al giro dopo
            return ""

    def _wait(self, url: str) -> Outcome:
        """Ogni 2 s rilegge solo l'HTML (nessuna azione sulla pagina) finché il blocco sparisce, il capo chiude la
        finestra o finiscono i 3 minuti."""
        while True:
            if self._closed():
                return self._blocked(url, CLOSED)
            hit, _why = blocked(None, "", page=self._page)
            if not hit:
                html = self._html()  # pagina leggibile e non più di blocco: si prosegue
                if html and not blocked(None, html)[0]:
                    return Outcome("page", url, html=html)
            if self.ctx.clock() >= self.until:
                return self._blocked(url, TIMEOUT)
            self.ctx.limiter.sleep(HANDOFF_POLL_SECONDS)

    def close(self) -> None:
        """Chiude la finestra e lascia il turno al sito dopo. Si può chiamare più volte."""
        if self._close is not None:
            _quiet(self._close)
        self._close = self._page = None
        if self._held:
            self._held = False
            ONE_AT_A_TIME.release()

    def finish(self, status: SourceStatus) -> None:
        """Stato finale della fonte per la finestra dell'app (dopo `attesa_capo`)."""
        if self._announced:
            self.ctx.on_status(status)
