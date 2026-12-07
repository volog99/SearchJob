"""Registro delle richieste di scrittura di un modulo (spec invio automatico §4.3 e §4.6).

Durante la riesecuzione si annotano le POST/PUT/PATCH verso il sito del modulo (dominio registrabile del modulo o
delle pagine raggiunte), esclusi gli analytics, divise per «fase»: la fase `i` va dal clic sull'«Avanti» del passo
`i` al clic successivo; l'ultima è il clic finale. Servono ai segnali che liberano un passo da `commits_on_advance`
(nessuna scrittura dopo quell'«Avanti», richiesta d'invio vista solo al clic finale) e al segnale «richiesta»
dell'esito (I8). Nel registro restano solo metodo, indirizzo e stato, mai il corpo."""

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from searchjob import jobs

WRITES = frozenset({"POST", "PUT", "PATCH"})
ANALYTICS = re.compile(r"analytic|collect|beacon|telemetry|track|gtag|gtm|pixel|sentry|hotjar|segment|mixpanel|"
                       r"amplitude|clarity|/logs?(?:/|$)|/events?(?:/|$)|/metrics?(?:/|$)", re.I)
_ID = re.compile(r"(?<=/)(?:\d+|[0-9a-f]{8}-[0-9a-f-]{27,}|[0-9a-f]{16,})(?=/|$)", re.I)
_CONTACT = re.compile(r"[^/]*@[^/]*|\+?\d[\d.-]{6,}\d")


@dataclass(frozen=True)
class Write:
    phase: int  # -1 = prima di ogni «Avanti»
    url: str
    status: int
    body: bool  # la richiesta portava dati

    @property
    def accepted(self) -> bool:
        return 200 <= self.status < 400


def url_pattern(url: str) -> str:
    """Il modello dell'indirizzo: host e percorso, senza query e con gli id al posto `{n}` (mai un valore)."""
    parts = urlsplit(url)
    path = _CONTACT.sub("{n}", _ID.sub("{n}", parts.path.rstrip("/")))
    return f"{(parts.hostname or '').lower()}{path}"


@dataclass
class RequestLog:
    form_url: str
    phase: int = -1
    writes: list[Write] = field(default_factory=list)
    sites: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self._add_site(self.form_url)

    def _add_site(self, url: str) -> None:
        if key := jobs.site_key(url or ""):
            self.sites.add(key)

    def attach(self, page: Any) -> None:
        page.on("response", self.seen)

    def mark(self, phase: int, page_url: str = "") -> None:
        """Subito prima del clic sull'«Avanti» del passo `phase` (o sul clic finale)."""
        self.phase = phase
        self._add_site(page_url)

    def seen(self, response: Any) -> None:
        request = response.request
        url = request.url or ""
        if request.method not in WRITES or ANALYTICS.search(url) or jobs.site_key(url) not in self.sites:
            return
        self.writes.append(Write(self.phase, url, int(response.status), bool(request.post_data_buffer)))

    def committed(self, phase: int) -> bool:
        """Dopo quell'«Avanti» una scrittura con dati è stata accettata: la candidatura può essere registrata."""
        return any(w.phase == phase and w.accepted and w.body for w in self.writes)

    def submit_pattern(self, final: int) -> str | None:
        """Il modello della richiesta d'invio: la prima scrittura accettata del clic finale."""
        return next((url_pattern(w.url) for w in self.writes if w.phase == final and w.accepted), None)


def quiet_steps(log: RequestLog, n_steps: int, submit_request: str | None, *, email_before_final: bool) -> list[bool]:
    """Per ogni passo, se la corsa dimostra che il suo «Avanti» non registra nulla (§4.3): nessuna scrittura
    accettata dopo, nessuna email di conferma prima del clic finale, richiesta d'invio (`submit_request`) vista solo
    al clic finale. L'ultimo passo è l'invio stesso: mai libero. Un segnale che non si può verificare vale «no»."""
    final = n_steps - 1
    seen_at = {w.phase for w in log.writes if submit_request and url_pattern(w.url) == submit_request}
    only_final = bool(submit_request) and seen_at == {final}
    return [i < final and only_final and not email_before_final and not log.committed(i) for i in range(n_steps)]
