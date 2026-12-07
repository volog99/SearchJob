"""Esito di un invio (spec 2026-12-07 §4.6): mai dal solo clic.

Tre segnali: la pagina (testo nuovo di conferma o indirizzo di conferma, `page_signal`), la richiesta d'invio (la
prima POST/PUT allo stesso sito del modulo o all'ATS entro 15 s, `RequestWatch`) e l'email dell'azienda entro 30
minuti (`mail/replies.py`, categoria `conferma`). `verdict` li riunisce: due prove, oppure l'email, confermano.
Qui si rileva soltanto (`wait_signals` dopo il clic, in `forms/agent.py` e `forms/replay.py`); il campo `outcome`
della candidatura e il periodico dei 30 minuti sono in `applications/sent_outcome.py`."""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Literal, Self
from urllib.parse import urlsplit

from searchjob.jobs.domains import is_ats, same_site

Verdict = Literal["confermata", "in_attesa", "incerto"]

CONFIRMED = re.compile(r"grazie|candidatura (è stata )?(inviata|ricevuta)|application (was )?(submitted|received)|"
                       r"thank you", re.I)
# parola intera in un segmento del percorso (mai nella query): /grazie, /thank-you, /application-confirmed
CONFIRM_URL = re.compile(r"(?<![a-z0-9])(thanks?([-_]?you)?|success(ful(ly)?)?|grazie|"
                         r"confirm(ed|ation|ata|ato|a)?)(?![a-z0-9])", re.I)
# negazioni nell'indirizzo intero: l'invio non è andato, oppure si chiede di confermare l'email o l'account
NEGATED_URL = re.compile(r"(?<![a-z0-9])((un|not?[-_]?)success(ful)?|fail(ed|ure)?|errors?|errore|"
                         r"confirm[-_]?(e-?mail|mail|account)|success=(false|0))(?![a-z0-9])", re.I)
REQUEST_WINDOW_S = 15.0
# analytics dello stesso sito (quelli di altri siti non contano comunque): percorso con una parola intera
ANALYTICS_PATH = re.compile(r"(^|[/._-])(collect|analytics|track(ing)?|beacon|telemetry|metrics|pixel|rum|"
                            r"events?|log(s|ging)?|stats?)([/._-]|$)", re.I)
_ID_SEGMENT = re.compile(r"^(\d+|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{16,})$", re.I)


@dataclass(frozen=True)
class Evidence:
    page: bool  # testo di conferma o URL «thank|success|grazie|confirm»
    request: bool  # POST/PUT d'invio allo stesso dominio, 2xx/3xx, senza `errors`
    email: bool | None  # conferma dell'azienda entro 30 minuti; None = non ancora guardata


def verdict(e: Evidence) -> Verdict:
    """Pagina e richiesta, oppure email: confermata. Un solo segnale: in attesa dell'email, poi incerto se dopo
    30 minuti non è arrivata (`email=False`). Nessun segnale: incerto."""
    if e.email or (e.page and e.request):
        return "confermata"
    if (e.page or e.request) and e.email is None:
        return "in_attesa"
    return "incerto"


def page_signal(before_text: str, after_text: str, before_url: str, after_url: str) -> bool:
    """Conferma sulla pagina: testo comparso dopo il clic che dice «inviata», oppure un indirizzo nuovo di conferma.
    Una parola già presente prima (piè di pagina con «Grazie», annuncio «Customer Success») non conta."""
    old = set(before_text.splitlines())
    if CONFIRMED.search("\n".join(line for line in after_text.splitlines() if line not in old)):
        return True
    return _confirm_url(after_url) and not _confirm_url(before_url)


def _confirm_url(url: str) -> bool:
    if NEGATED_URL.search(url):
        return False
    return any(CONFIRM_URL.search(segment) for segment in urlsplit(url).path.split("/"))


def url_model(url: str) -> str:
    """Modello dell'indirizzo della richiesta d'invio (per `FormRecipe.submit_request`): senza query né frammento,
    numeri e codici sostituiti da `*`."""
    if not url:
        return ""
    parts = urlsplit(url)
    path = "/".join("*" if _ID_SEGMENT.match(seg) else seg for seg in parts.path.split("/"))
    return f"{parts.scheme}://{parts.netloc}{path}"


@dataclass(frozen=True)
class SubmitRequest:
    url_model: str
    status: int
    ok: bool  # 2xx/3xx e senza `errors` nel JSON


def _has_errors(response: Any) -> bool:
    """`errors` nel JSON (GraphQL risponde 200 anche quando rifiuta). Un JSON illeggibile non è una prova."""
    if "json" not in (response.headers.get("content-type") or "").lower():
        return False
    try:
        body = response.json()
    except Exception:  # noqa: BLE001 - corpo non disponibile o rotto: nessuna prova d'invio
        return True
    return isinstance(body, dict) and bool(body.get("errors"))


class RequestWatch:
    """Ascolta le risposte della pagina dal clic su «Invia» e tiene la prima richiesta d'invio: POST o PUT (modulo,
    `fetch` o XHR, mai un beacon) verso lo stesso sito del modulo o un ATS noto, entro 15 s, analytics escluse.

    Uso: `with RequestWatch(page, page.url) as watch: clic`; poi `watch.signal`."""

    def __init__(self, page: Any, form_url: str, *, window_s: float = REQUEST_WINDOW_S,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.page, self.form_url, self.window_s, self.clock = page, form_url, window_s, clock
        self.found: SubmitRequest | None = None
        self._start = 0.0
        self._born: list[Any] = []  # richieste nate dopo l'inizio dell'ascolto (Playwright tiene lo stesso oggetto)

    def __enter__(self) -> Self:
        self._start = self.clock()
        self.page.on("request", self._on_request)
        self.page.on("response", self._on_response)
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None,
                 tb: TracebackType | None) -> None:
        self.page.remove_listener("request", self._on_request)
        self.page.remove_listener("response", self._on_response)

    def _on_request(self, request: Any) -> None:
        self._born.append(request)

    @property
    def signal(self) -> bool:
        return self.found is not None and self.found.ok

    def _counts(self, request: Any) -> bool:
        if not any(request is born for born in self._born):  # partita prima del clic: non è l'invio
            return False
        if request.method not in ("POST", "PUT") or request.resource_type not in ("document", "fetch", "xhr"):
            return False
        if not (same_site(request.url, self.form_url) or is_ats(request.url)):
            return False
        return not ANALYTICS_PATH.search(urlsplit(request.url).path)

    def _on_response(self, response: Any) -> None:  # metodo Python, mai un builtin (errore 581)
        if self.found is not None or self.clock() - self._start > self.window_s or not self._counts(response.request):
            return
        status = response.status
        ok = 200 <= status < 400 and (status >= 300 or not _has_errors(response))
        self.found = SubmitRequest(url_model(response.url), status, ok)


SIGNAL_GRACE_S = 1.0  # visto un segnale, quanto si aspetta ancora l'altro (testo dopo la risposta, o il contrario)
POLL_MS = 250


def body_text(page: Any) -> str:
    try:
        return page.locator("body").inner_text(timeout=5000) or ""
    except Exception:  # noqa: BLE001 - pagina in navigazione o chiusa: nessun testo, nessun segnale
        return ""


def wait_signals(page: Any, watch: RequestWatch, before_text: str, before_url: str, *,
                 window_s: float = REQUEST_WINDOW_S, grace_s: float = SIGNAL_GRACE_S,
                 clock: Callable[[], float] = time.monotonic) -> Evidence:
    """Dopo il clic su «Invia» (dentro `with watch`): si aspettano pagina e richiesta fino a `window_s`; visto uno
    dei due, l'altro ancora per `grace_s`. Mai un altro clic. L'email resta da guardare (`email=None`)."""
    start, first = clock(), None
    while True:
        seen = page_signal(before_text, body_text(page), before_url, page.url)
        now = clock()
        if seen and watch.found is not None:
            break
        if (seen or watch.found is not None) and first is None:
            first = now
        if now - start >= window_s or (first is not None and now - first >= grace_s):
            break
        page.wait_for_timeout(POLL_MS)  # gli eventi della pagina (risposte) arrivano durante l'attesa
    return Evidence(page=seen, request=watch.signal, email=None)
