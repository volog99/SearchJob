"""Passaggio al capo nel browser visibile (spec §4.3, §10 scelta 3B).

Quando un sito blocca la lettura (anti-bot, CAPTCHA, muro di accesso, 403, 429), la pagina si apre in una finestra
visibile di Chromium (`launch_chromium(headed=True)`, come «Impara un sito»), in un contesto **nuovo e vuoto**:
nessun cookie, profilo o account del capo. Il capo risolve lui il controllo; l'automazione intanto **non tocca** la
pagina (nessun clic, tasto o script): ogni 2 s rilegge solo l'HTML e richiama `policy.blocked`. Quando il blocco
sparisce la lettura continua da sola nella stessa finestra (stesso ritmo e tetto di pagine), poi la finestra si
chiude. Dopo 3 minuti senza esito, o se il capo chiude la finestra: `bloccata` con il link e «Incolla il testo».
I passaggi partono **dopo** la raccolta automatica (`run_pending`, chiamato dal servizio), uno alla volta: l'attesa
del capo non ferma un raccoglitore e non consuma la scadenza delle altre fonti. Con un'altra finestra già aperta
(un'altra indagine) il turno non si aspetta: la fonte resta `bloccata` subito.
Nessuno strumento di evasione: il controllo lo risolve solo il capo."""

import logging
import threading
from collections.abc import Callable
from contextlib import ExitStack
from types import SimpleNamespace
from typing import Any

from searchjob.inquiry.collectors.pages import PAGE_TIMEOUT_MS, Outcome
from searchjob.inquiry.policy import HANDOFF_POLL_SECONDS, HANDOFF_SECONDS, blocked
from searchjob.inquiry.types import CollectContext, Evidence, SourceStatus

log = logging.getLogger(__name__)

ONE_AT_A_TIME = threading.Lock()  # una sola finestra visibile in attesa del capo, in tutto il processo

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


def _address(url: str) -> str:
    return url.split("#", 1)[0]


def open_window(ctx: CollectContext) -> tuple[Any, Callable[[], None]]:
    """Chromium visibile con lo stesso Playwright del Chromium nascosto del lavoro (Playwright sincrono non ne
    regge due nello stesso thread). Ritorna la pagina e la funzione che chiude tutto."""
    from searchjob.core.browser import in_use_scope, launch_chromium, new_page

    driver = SimpleNamespace(chromium=ctx.browser().browser_type)
    stack = ExitStack()
    stack.enter_context(in_use_scope())
    try:
        browser = launch_chromium(driver, headed=True)
        stack.callback(_quiet, browser.close)
        page = new_page(browser)  # contesto nuovo e vuoto
        stack.callback(_quiet, page.close)
    except BaseException:
        stack.close()
        raise
    return page, stack.close


class Handoff:
    """La finestra visibile di un sito bloccato. Stessa interfaccia di `pages.BrowserReader` (`read`, `close`):
    la prima `read` apre la finestra sulla pagina bloccata e aspetta il capo, le altre continuano la lettura."""

    def __init__(self, ctx: CollectContext, *, site: str, link: str, reason: str) -> None:
        self.ctx, self.site, self.link, self.reason = ctx, site, link, reason
        self.until = 0.0
        self._page: Any = None
        self._document: tuple[int, set[str]] | None = None  # stato HTTP e indirizzi dell'ultimo documento
        self._close: Callable[[], None] | None = None
        self._held = self._announced = self._started = self._asking = False

    def _blocked(self, url: str, why: str) -> Outcome:
        return Outcome("blocked", url, reason=f"{self.reason}; {why}" if self.reason else why)

    def start(self, url: str) -> Outcome:
        self._started = True
        if not ONE_AT_A_TIME.acquire(blocking=False):  # un'altra finestra è aperta: nessuna attesa del turno
            return self._blocked(url, BUSY)
        self._held = True
        try:
            from searchjob.jobs import guard_requests

            self._page, self._close = open_window(self.ctx)
            guard_requests(self._page, url)  # anche il capo resta fuori dalla rete di casa
            self._page.on("response", self._loaded)  # solo ascolto
        except Exception:  # noqa: BLE001 - Chromium visibile assente o schermo non disponibile
            log.info("Indagine: finestra visibile non aperta per %s", self.site, exc_info=True)
            self.close()
            return self._blocked(url, NO_WINDOW)
        self.until = self.ctx.clock() + HANDOFF_SECONDS  # tempo proprio: non quello della raccolta automatica
        self._announced = True
        self.ctx.on_status(SourceStatus(site=self.site, status="attesa_capo", url=url, detail=WAITING))
        self._ask()
        self.ctx.limiter.wait(url)  # stesso ritmo: ≥ 5 s dall'ultima pagina di questo sito
        return self._visit(url)

    def read(self, url: str) -> Outcome:
        """Prima pagina: la finestra sulla pagina bloccata. Le altre: stessa finestra, tetto di pagine e ritmo del
        sito, entro il tempo dell'attesa del capo."""
        if not self._started:
            return self.start(url)
        if self._page is None:
            return Outcome("skipped", url, reason="tempo finito")
        with self.ctx.limiter.slot(url, self.until) as ok:
            if not ok:
                return Outcome("skipped", url, reason="tempo finito")
            return self._visit(url)

    def _visit(self, url: str) -> Outcome:
        self._document = None
        try:
            self._page.goto(url, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
        except Exception:  # noqa: BLE001 - pagina lenta o in verifica: si aspetta lo stesso, rileggendo l'HTML
            log.debug("Indagine: caricamento lento nella finestra visibile", exc_info=True)
        outcome = None
        try:
            outcome = self._wait(url)
            return outcome
        finally:
            if self._asking:  # l'attesa è finita, anche con un errore: l'avviso nell'app si toglie
                self._asking = False
                self.ctx.report(f"Continuo la lettura di {self.site}" if outcome and outcome.kind == "page"
                                else f"Controllo non risolto su {self.site}: continuo l'indagine")

    def _ask(self) -> None:
        """La frase nel lavoro in corso accende l'avviso in tutta l'app (`useHandoffWarning.ts`)."""
        if not self._asking:
            self._asking = True
            self.ctx.report(f"Aspetto il tuo controllo su {self.site}")

    def _loaded(self, response: Any) -> None:
        """Nuovo documento principale: il suo stato HTTP sostituisce il precedente. Vale anche per l'indirizzo di
        partenza, finché il browser non è passato a quello nuovo."""
        try:
            if response.request.is_navigation_request() and response.frame == self._page.main_frame:
                self._document = (response.status, {_address(response.url), _address(self._page.url)})
        except Exception:  # noqa: BLE001 - finestra in chiusura
            log.debug("Indagine: risposta non letta nella finestra visibile", exc_info=True)

    def _status(self) -> int | None:
        if self._document is None or _address(self._page.url) not in self._document[1]:
            return None
        return self._document[0]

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
        finestra o finiscono i 3 minuti. Lo stato HTTP (403, 429, 401…) è del documento caricato: cade solo con un
        nuovo caricamento o un cambio di indirizzo, non perché il testo cambia (conto alla rovescia)."""
        while True:
            if self._closed():
                return self._blocked(url, CLOSED)
            html = self._html()
            if html:
                current = self._status()
                hit, _why = blocked(current, html, page=self._page)
                if not hit:
                    return Outcome("page", url, html=html, status=current)
            if self.ctx.clock() >= self.until:
                return self._blocked(url, TIMEOUT)
            if html:
                self._ask()  # anche un blocco che torna su una pagina successiva
            self.ctx.limiter.sleep(HANDOFF_POLL_SECONDS)

    def close(self) -> None:
        """Chiude la finestra e lascia il turno. Si può chiamare più volte."""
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


def run_pending(ctx: CollectContext) -> list[tuple[str, list[Evidence], SourceStatus]]:
    """I passaggi al capo rinviati (`ctx.handoffs`), uno alla volta, dopo la raccolta automatica. Ritorna per ognuno
    (chiave del soggetto, prove nuove, stato finale); un sito si passa al capo una volta sola per indagine."""
    done: list[tuple[str, list[Evidence], SourceStatus]] = []
    sites: set[str] = set()
    while ctx.handoffs:
        item = ctx.handoffs.pop(0)
        if item.site in sites:
            continue
        sites.add(item.site)
        try:
            evidence, status = item.resume()
        except Exception:  # noqa: BLE001 - un passaggio rotto resta su quel sito
            log.info("Indagine: passaggio al capo non riuscito per %s", item.site, exc_info=True)
            evidence, status = [], SourceStatus(site=item.site, status="errore", detail="lettura non riuscita")
        done.append((item.subject_key, evidence, status))
    return done
