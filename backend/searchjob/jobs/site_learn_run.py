"""Esecuzione di «Impara un sito» (F56), in un thread che possiede la finestra del browser.

L'utente accede da sé nella finestra VISIBILE e risolve da sé un eventuale CAPTCHA: qui non si risolve nulla e non si
usa nessuno strumento contro i blocchi. Finito l'accesso i cookie vanno nella cassaforte chiusa (`site_session`), la
finestra si chiude e la ricetta si impara come per un sito pubblico, ma con quei cookie. Ogni passo si salva
(`site_learning`): dopo un riavvio o una pausa `start` riprende da `step`. robots.txt e termini del sito sono
solo informazione, mai un blocco; il ritmo delle richieste per sito resta quello del limitatore."""

import logging
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urlsplit

from parsel import Selector
from sqlmodel import Session, select

from searchjob.core import audit, errors
from searchjob.core.db import engine
from searchjob.core.vault import VaultLocked
from searchjob.jobs import site_learning as sl
from searchjob.jobs import site_session
from searchjob.jobs.domains import same_site
from searchjob.jobs.limits import limits
from searchjob.jobs.manual import USER_AGENT, fetch_page
from searchjob.jobs.models import Source, SourceRecipe
from searchjob.jobs.recipe import Login, Recipe, run_recipe
from searchjob.jobs.recipe_learn import PREVIEW, NeedsCostConfirmation, learn_recipe

log = logging.getLogger(__name__)

LOGIN_TIMEOUT = 600.0  # secondi di attesa dell'accesso, poi pausa con domanda
TICK = 0.5
ASK_LOGIN = "Accedi al sito nella finestra che si è aperta (se compare un CAPTCHA risolvilo tu). Poi continuo da solo."
ASK_VAULT = "La cassaforte è chiusa: sbloccala per salvare l'accesso, poi continuo da solo."
LOGGED_IN_GUESSES = ("a[href*='logout' i]", "a[href*='signout' i]", "a[href*='esci' i]", "[data-logged-in]")
_threads: dict[uuid.UUID, threading.Thread] = {}
_lock = threading.Lock()


@dataclass
class PageState:
    url: str
    has_password: bool
    captcha: bool


class Driver(Protocol):
    def open(self, url: str) -> None: ...
    def state(self) -> PageState: ...
    def cookies(self) -> list[dict[str, Any]]: ...
    def close(self) -> None: ...


class PlaywrightDriver:
    """Chromium con la finestra visibile. Niente screenshot, niente tracce, niente salvataggio della pagina."""

    def __init__(self) -> None:
        from playwright.sync_api import sync_playwright

        from searchjob.core.browser import in_use_scope, launch_chromium, new_page

        self._scope = in_use_scope()  # il monitor conta la finestra finché resta aperta
        self._scope.__enter__()
        self._pw = sync_playwright().start()
        try:
            self._browser = launch_chromium(self._pw, headed=True)
            self._page = new_page(self._browser)
        except Exception:
            self._pw.stop()
            self._scope.__exit__(None, None, None)
            raise

    def open(self, url: str) -> None:
        self._page.goto(url, wait_until="commit")

    def state(self) -> PageState:
        page = self._page
        captcha = ".g-recaptcha, .h-captcha, iframe[src*='recaptcha'], iframe[src*='hcaptcha'], iframe[src*='challenges.cloudflare']"
        return PageState(page.url, page.locator("input[type=password]").count() > 0,
                         page.locator(captcha).count() > 0)

    def cookies(self) -> list[dict[str, Any]]:
        return list(self._page.context.cookies())

    def close(self) -> None:
        for step in (self._browser.close, self._pw.stop):
            try:
                step()
            except Exception:  # noqa: BLE001 - finestra già chiusa dall'utente
                log.info("finestra già chiusa")
        self._scope.__exit__(None, None, None)


def _bare(url: str) -> str:
    p = urlsplit(url)
    return f"{p.netloc}{p.path}".rstrip("/").lower()


def logged_in(state: PageState, login_url: str) -> bool:
    """Riconosce l'accesso: nessun campo password, nessun CAPTCHA e non più sulla pagina di accesso."""
    return not state.has_password and not state.captcha and _bare(state.url) != _bare(login_url)


def logged_in_marker(html: str) -> str | None:
    page = Selector(text=html or "<html></html>")
    return next((css for css in LOGGED_IN_GUESSES if page.css(css)), None)


def _note(learning_id: uuid.UUID, event: str | None = None, **changes: Any) -> sl.SiteLearning:
    with Session(engine) as s:
        return sl.update(s, learning_id, event=event, **changes)


def _row(learning_id: uuid.UUID) -> sl.SiteLearning:
    with Session(engine) as s:
        row = s.get(sl.SiteLearning, learning_id)
        if row is None:
            raise LookupError("Apprendimento non trovato")
        s.expunge(row)
        return row


def _wait_login(learning_id: uuid.UUID, make_driver: Callable[[], Driver], login_url: str, timeout: float,
                tick: float, store: Any) -> bool:
    """True se l'accesso è finito e salvato; False se annullato o se l'attesa è finita (pausa con domanda)."""
    row = _note(learning_id, "Apro la finestra per l'accesso", status="accesso", question=ASK_LOGIN, answer=None)
    driver = make_driver()
    captchas, in_captcha, vault_asked = row.captchas, False, False
    try:
        driver.open(login_url)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            row = _row(learning_id)
            if row.status == "annullata" or row.answer == "annulla":
                with Session(engine) as s:
                    cancel(s, learning_id, row.source_id, store)
                return False
            if row.answer == "pausa":  # la finestra si chiude; si riprende da qui con «Riprendi»
                _note(learning_id, "In pausa: la finestra si chiude", status="in_pausa", question=None, answer=None)
                return False
            state = driver.state()
            if state.captcha and not in_captcha:
                captchas += 1
                register_captcha(row.source_id)
                _note(learning_id, "Compare un CAPTCHA: lo risolvi tu nella finestra", captchas=captchas,
                      question="Risolvi il CAPTCHA nella finestra del browser, poi continuo da solo.")
            elif in_captcha and not state.captcha:
                _note(learning_id, question=ASK_LOGIN)
            in_captcha = state.captcha
            if row.answer == "fatto" and not logged_in(state, login_url):
                _note(learning_id, "Non vedo ancora l'accesso: continua nella finestra", answer=None)
            if logged_in(state, login_url):
                try:
                    site_session.save(_source_id(learning_id), driver.cookies(), store=store)
                except VaultLocked:
                    if not vault_asked:
                        _note(learning_id, "Cassaforte chiusa", question=ASK_VAULT)
                        vault_asked = True
                else:
                    _note(learning_id, "Accesso riconosciuto e salvato nella cassaforte", step="lettura",
                          question=None, answer=None)
                    return True
            time.sleep(tick)
        _note(learning_id, "Accesso non completato: in pausa", status="in_pausa",
              question="Non vedo l'accesso. Vuoi riprovare?")
        return False
    finally:
        driver.close()


def register_captcha(source_id: uuid.UUID) -> None:
    """Un CAPTCHA incontrato va nel registro (il conteggio dei 30 giorni): mai un errore per questo."""
    try:
        with Session(engine) as s:
            audit.record(s, "impara-sito", sl.CAPTCHA_EVENT, to=str(source_id))
            s.commit()
    except Exception:  # noqa: BLE001 - il registro è accessorio: l'accesso dell'utente non si ferma
        log.info("CAPTCHA non registrato")


def _source_id(learning_id: uuid.UUID) -> uuid.UUID:
    return _row(learning_id).source_id


def _fetch_with_cookies(session: Session, cookies: list[dict[str, Any]], origin: str) -> Callable[[str], str]:
    lim, robots = limits(session), dict[str, Any]()

    def fetch(url: str) -> str:
        with site_session.client(cookies, origin=origin, timeout=20, headers={"User-Agent": USER_AGENT}) as client:
            return fetch_page(url, client, robots, respect_robots=False, lim=lim)  # robots: solo informazione

    return fetch


def _learn(learning_id: uuid.UUID, store: Any) -> None:
    row = _row(learning_id)
    _note(learning_id, "Leggo il sito con l'accesso e preparo la ricetta", status="lettura", question=None)
    with Session(engine) as s:
        source = s.get(Source, row.source_id)
        if source is None:
            _note(learning_id, "Fonte non più presente", status="annullata")
            return
        url = source.config.get("url") or ""
        cookies = site_session.load(row.source_id, store=store) if row.login_url else []
        fetch = _fetch_with_cookies(s, cookies, url)
        try:
            # le pagine dopo l'accesso sono testo personale: `learn_recipe` le manda con il tipo predefinito
            # (`Data.PERSONAL_TEXT`), cioè pseudonimizzate se il modello è in cloud, mai senza `route`
            learned = learn_recipe(s, row.profile_id, url, confirmed=row.confirmed, fetch_http=fetch,
                                   fetch_browser=fetch)
        except NeedsCostConfirmation as exc:
            _note(learning_id, "Serve la conferma del costo", status="in_pausa", step="lettura",
                  question=f"Imparare la lettura costa circa {exc.estimate} token: confermi?")
            return
        if _row(learning_id).answer == "annulla":
            cancel(s, learning_id, row.source_id, store)
            return
        if learned.recipe is None:
            _note(learning_id, learned.reason, status="errore", question=None)
            return
        login = None
        if row.login_url and (row.login_ok or same_site(row.login_url, url)):
            login = Login(url=row.login_url, logged_in=logged_in_marker(fetch(url)))
        recipe: Recipe = learned.recipe.model_copy(update={"login": login})
    draft = {"preview": learned.preview, "reason": learned.reason, "recipe": recipe.model_dump(exclude_none=True)}
    if _row(learning_id).answer == "pausa":  # pausa chiesta durante la lettura: il lavoro fatto non si perde
        _note(learning_id, "In pausa: la ricetta è pronta, riprendi per vedere l'anteprima", status="in_pausa",
              step="ricetta", question=None, answer=None, draft=draft)
        return
    _note(learning_id, "Ricetta pronta: controlla l'anteprima", status="anteprima", step="ricetta", question=None,
          draft=draft)


def rerun_preview(session: Session, row: sl.SiteLearning, recipe: Recipe, store: Any = None) -> list[dict[str, Any]]:
    """Anteprima con le istruzioni corrette a mano: stessa pagina di partenza, stessi cookie, nessuna AI. Se la
    pagina non si legge resta l'anteprima di prima (lo dice chi chiama)."""
    source = session.get(Source, row.source_id)
    url = (source.config.get("url") if source else "") or recipe.start_url
    cookies = site_session.load(row.source_id, store=store) if row.login_url else []
    fetch = _fetch_with_cookies(session, cookies, url)
    probe = recipe.model_copy(update={"start_url": url, "pagination": None})
    return run_recipe(probe, fetch, "", "", max_details=PREVIEW)[:PREVIEW]


def drop_unused_session(session: Session, source_id: uuid.UUID, store: Any = None) -> None:
    """Un accesso salvato che nessuna ricetta usa (apprendimento annullato o scartato) esce dalla cassaforte."""
    saved = session.exec(select(SourceRecipe).where(SourceRecipe.source_id == source_id)).first()
    if saved is None or not (saved.recipe or {}).get("login"):
        site_session.forget(source_id, store=store)


def cancel(session: Session, learning_id: uuid.UUID, source_id: uuid.UUID, store: Any = None) -> None:
    _note(learning_id, "Annullato", status="annullata", question=None, answer=None)
    drop_unused_session(session, source_id, store)


def save_recipe(session: Session, source: Source, recipe: dict[str, Any]) -> None:
    """Anteprima accettata: la ricetta diventa quella della fonte."""
    saved = session.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).first() or SourceRecipe(
        source_id=source.id)
    saved.recipe, saved.status, saved.failures = Recipe.model_validate(recipe).model_dump(exclude_none=True), "valida", 0
    source.kind = "recipe_page"
    session.add_all([saved, source])


def _source_url(source_id: uuid.UUID) -> str:
    with Session(engine) as s:
        source = s.get(Source, source_id)
        return (source.config.get("url") or "") if source else ""


def _login_trusted(row: sl.SiteLearning) -> bool:
    return bool(row.login_url) and (row.login_ok or same_site(row.login_url or "", _source_url(row.source_id)))


def _login_allowed(learning_id: uuid.UUID, row: sl.SiteLearning) -> bool:
    """La pagina di accesso la dà l'utente o sta nel dominio registrabile della fonte; se no, prima di aprire la
    finestra si chiede conferma mostrando l'indirizzo completo."""
    if _login_trusted(row):
        return True
    if row.answer == "si":
        _note(learning_id, "Pagina di accesso confermata", login_ok=True, answer=None, question=None)
        return True
    _note(learning_id, "La pagina di accesso è su un altro sito: chiedo conferma", status="in_pausa",
          question=f"La pagina di accesso non è sul sito della fonte. Apro questo indirizzo? {row.login_url}")
    return False


def _access_stage(learning_id: uuid.UUID, row: sl.SiteLearning, make_driver: Callable[[], Driver],
                  login_timeout: float, tick: float, store: Any) -> bool:
    """Accesso (se serve). True se si può passare alla lettura; False se il giro finisce qui (domanda, pausa,
    annullo, o solo «Rifai accesso»)."""
    if row.login_url and not _login_allowed(learning_id, row):
        return False
    if not row.login_url or site_session.has(row.source_id, store=store):
        _note(learning_id, "Accesso già salvato" if row.login_url else "Sito senza accesso", step="lettura")
    elif not _wait_login(learning_id, make_driver, row.login_url, login_timeout, tick, store):
        return False
    elif row.only_login:
        _note(learning_id, "Accesso rifatto", status="finita", step="ricetta", only_login=False)
        return False
    return True


def run(learning_id: uuid.UUID, *, make_driver: Callable[[], Driver] = PlaywrightDriver,
        login_timeout: float = LOGIN_TIMEOUT, tick: float = TICK, store: Any = None, one_step: bool = False) -> None:
    """Un giro dal punto in cui si era: accesso (se serve) e lettura. Con `one_step` («Avanti un passo») si ferma in
    pausa alla fine dell'accesso. Gli errori restano su questa fonte."""
    try:
        row = _row(learning_id)
        if row.step == "accesso":
            if not _access_stage(learning_id, row, make_driver, login_timeout, tick, store):
                return
            if one_step:
                _note(learning_id, "Passo fatto: accesso. In pausa", status="in_pausa", question=None)
                return
        if _row(learning_id).step == "lettura":
            _learn(learning_id, store)
        elif row.step == "ricetta" and row.draft and row.status == "avvio":  # ripresa dopo una pausa a ricetta pronta
            _note(learning_id, "Ricetta pronta: controlla l'anteprima", status="anteprima")
    except Exception as exc:  # noqa: BLE001 - l'errore resta su questa fonte, con una frase in italiano
        log.warning("Impara un sito: %s", errors.friendly(exc))
        try:
            _note(learning_id, errors.friendly(exc), status="errore", question=None)
        except Exception:  # noqa: BLE001 - riga cancellata nel frattempo (fonte tolta)
            log.info("apprendimento non più presente")


def start(learning_id: uuid.UUID, **options: Any) -> bool:
    """Avvia (o riprende) in background. False se un thread di questo apprendimento è già in corso."""
    with _lock:
        running = _threads.get(learning_id)
        if running is not None and running.is_alive():
            return False
        thread = threading.Thread(target=run, args=(learning_id,), kwargs=options, daemon=True,
                                  name=f"searchjob-impara-{learning_id.hex[:6]}")
        _threads[learning_id] = thread
        thread.start()
        return True


def running(learning_id: uuid.UUID) -> bool:
    thread = _threads.get(learning_id)
    return thread is not None and thread.is_alive()
