"""Stipendio di riferimento ufficiale: guadagno lordo mensile medio in Italia per grande gruppo ISCO-08.

Fonte: Eurostat, tabella `earn_ses22_49`, retribuzioni lorde ANNUE con tredicesima e premi (indagine sulla struttura delle retribuzioni 2022), riuso con citazione
della fonte: https://ec.europa.eu/eurostat/help/copyright-notice. Il netto è una stima di SearchJob: Eurostat non ne
risponde. Si scarica la tabella di tutti i gruppi: non esce nessun dato dell'utente, neppure il suo codice ISCO."""

import json
import logging
import threading
import time
from datetime import timedelta
from typing import Any

import httpx
from pydantic import BaseModel, Field, ValidationError
from sqlmodel import Session

from searchjob.applications.models import Application
from searchjob.core import extcache
from searchjob.core.config import settings
from searchjob.jobs import isco_of_title, net_monthly
from searchjob.jobs.models import Job, JobPosting

log = logging.getLogger(__name__)

TABLE = "earn_ses22_49"
API_URL = f"https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/{TABLE}"
SOURCE_URL = f"https://ec.europa.eu/eurostat/databrowser/view/{TABLE}/default/table"
# totale dei sessi, retribuzione lorda, in euro, imprese da 10 addetti (il «totale» per l'Italia è vuoto),
# industria e servizi senza la pubblica amministrazione
PARAMS = {"format": "JSON", "geo": "IT", "sex": "T", "indic_se": "ERN", "unit": "EUR", "sizeclas": "GE10",
          "nace_r2": "B-S_X_O"}
LABELS = {
    "OC0": "forze armate",
    "OC1": "dirigenti",
    "OC2": "professioni intellettuali e scientifiche",
    "OC3": "professioni tecniche intermedie",
    "OC4": "impiegati d'ufficio",
    "OC5": "professioni dei servizi e delle vendite",
    "OC6": "agricoltori e addetti a foreste e pesca specializzati",
    "OC7": "artigiani e operai specializzati",
    "OC8": "conduttori di impianti e macchinari e addetti al montaggio",
    "OC9": "professioni non qualificate",
}
MAX_AGE = timedelta(days=365)
RETRY_AFTER = timedelta(hours=1)  # dopo un tentativo fallito non si riprova a ogni apertura della pagina
TIMEOUT = 8.0  # tetto totale; ogni attesa di rete è più corta
MONTHS = 13
MAX_BYTES = 1_000_000  # la tabella filtrata è di pochi KB
_transport: httpx.BaseTransport | None = None  # sostituito nei test
_clock = time.monotonic  # idem
_lock = threading.Lock()  # al primo uso parte una richiesta sola


class ReferencePay(BaseModel):
    group: str  # OC1…OC9
    label: str
    gross_year: float  # € lordi l'anno, media (la RAL si confronta con questa)
    year: int
    updated: str  # data dell'ultimo aggiornamento Eurostat
    source_url: str = SOURCE_URL
    net_month: float | None = None  # stima di SearchJob, in 13 mensilità


class Group(BaseModel):
    code: str
    label: str


class ReferenceOut(BaseModel):
    reference: ReferencePay | None = None
    source: str | None = None  # titolo (gruppo dedotto) | scelto
    message: str | None = None  # perché la cifra manca
    groups: list[Group] = Field(default_factory=lambda: [Group(code=c, label=v) for c, v in LABELS.items()
                                                         if c != "OC0"])


class _Table(BaseModel):
    updated: str = Field(min_length=10)
    year: int
    groups: dict[str, float]


def _parse(data: Any) -> _Table:
    """JSON-stat: tutte le dimensioni tranne `isco08` devono avere una sola voce (filtri applicati)."""
    ids, sizes = data["id"], data["size"]
    if any(size != 1 for dim, size in zip(ids, sizes, strict=True) if dim != "isco08"):
        raise ValueError("filtri non applicati")
    values = data["value"]
    if isinstance(values, list):
        values = {str(i): v for i, v in enumerate(values)}
    index = data["dimension"]["isco08"]["category"]["index"]  # con le altre dimensioni a 1, è la posizione
    groups = {code: float(v) for code, i in index.items()
              if code in LABELS and isinstance(v := values.get(str(i)), int | float) and v > 0}
    if not groups:
        raise ValueError("tabella senza valori")  # non va in cache per un anno
    year = next(iter(data["dimension"]["time"]["category"]["index"]))
    return _Table(updated=str(data["updated"])[:10], year=int(year), groups=groups)


def _download() -> _Table:
    deadline = _clock() + TIMEOUT
    body = bytearray()

    def check() -> None:
        if len(body) > MAX_BYTES or _clock() > deadline:
            raise ValueError("risposta troppo grande o troppo lenta")

    with httpx.Client(timeout=httpx.Timeout(4.0, connect=3.0), transport=_transport) as client:
        with client.stream("GET", API_URL, params=PARAMS) as response:
            response.raise_for_status()
            check()
            for chunk in response.iter_bytes():
                body += chunk
                check()
    return _parse(json.loads(body))


def _cached() -> tuple[_Table | None, bool]:
    entry = extcache.read("eurostat", TABLE, max_age=MAX_AGE)
    try:
        cached = _Table.model_validate(entry.value) if entry else None
    except ValidationError:
        cached = None
    return cached, bool(cached and entry and entry.fresh)


def _table() -> _Table | None:
    """Cache fresca, altrimenti si scarica; senza rete vale la cache scaduta, senza cache nulla."""
    cached, fresh = _cached()
    if fresh or not settings.SOURCES_ONLINE:
        return cached
    with _lock:
        cached, fresh = _cached()  # un altro filo può averla appena scaricata
        return cached if fresh else _refresh(cached)


def _refresh(cached: _Table | None) -> _Table | None:
    failed = extcache.read("eurostat", "errore", max_age=RETRY_AFTER)
    if failed and failed.fresh:
        return cached
    try:
        table = _download()
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError, StopIteration) as exc:
        log.warning("Eurostat non disponibile: %s", type(exc).__name__)
        extcache.write("eurostat", "errore", True)
        return cached
    extcache.write("eurostat", TABLE, table.model_dump())
    return table


def reference(isco: str | None, *, comune: str | None = None) -> ReferencePay | None:
    """`None` senza codice ISCO, senza dato per il gruppo o senza rete e cache: mai un errore."""
    code = (isco or "").strip()
    return _pay(_table(), f"OC{code[0]}", comune) if code[:1].isdigit() else None


def _pay(table: _Table | None, group: str, comune: str | None) -> ReferencePay | None:
    if not table or not (gross := table.groups.get(group)):
        return None
    net = net_monthly(gross, comune=comune, months=MONTHS)
    return ReferencePay(group=group, label=LABELS[group], gross_year=gross, year=table.year, updated=table.updated,
                        net_month=round(net.value) if net else None)


def for_offer(session: Session, app: Application, chosen: str | None = None) -> ReferenceOut:
    """Il gruppo scelto a mano, altrimenti quello dedotto dal titolo; se la cifra manca si dice perché."""
    job = session.get(Job, app.job_id)
    posting = JobPosting.model_validate((job.data if job else None) or {})
    code = chosen[2:] if chosen else isco_of_title(posting.title)
    if not code or not code[:1].isdigit():
        return ReferenceOut(message="Non riconosco il mestiere dal titolo dell'annuncio. "
                                    "Scegli il gruppo per vedere la media ufficiale.")
    out = ReferenceOut(source="scelto" if chosen else "titolo")
    table = _table()
    out.reference = _pay(table, f"OC{code[0]}", posting.comune or posting.location)
    if not table and not settings.SOURCES_ONLINE:
        out.message = "La media ufficiale Eurostat non è disponibile: la lettura in rete è spenta."
    elif not table:
        out.message = ("La media ufficiale Eurostat ora non si può scaricare: la prima volta serve la connessione. "
                       "Riprova più tardi.")
    elif not out.reference:
        out.message = "Eurostat non pubblica il dato italiano per questo gruppo."
    return out
