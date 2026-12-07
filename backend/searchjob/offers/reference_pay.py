"""Stipendio di riferimento ufficiale: guadagno lordo mensile medio in Italia per grande gruppo ISCO-08.

Fonte: Eurostat, tabella `earn_ses22_48` (indagine sulla struttura delle retribuzioni 2022), riuso con citazione
della fonte: https://ec.europa.eu/eurostat/help/copyright-notice. Il netto è una stima di SearchJob: Eurostat non ne
risponde. Si scarica la tabella di tutti i gruppi: non esce nessun dato dell'utente, neppure il suo codice ISCO."""

import json
import logging
import time
from datetime import timedelta
from typing import Any

import httpx
from pydantic import BaseModel, Field, ValidationError

from searchjob.core import extcache
from searchjob.jobs import net_monthly

log = logging.getLogger(__name__)

TABLE = "earn_ses22_48"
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
TIMEOUT = 8.0
MAX_BYTES = 1_000_000  # la tabella filtrata è di pochi KB
_transport: httpx.BaseTransport | None = None  # sostituito nei test


class ReferencePay(BaseModel):
    group: str  # OC1…OC9
    label: str
    gross_month: float  # € lordi al mese, media
    year: int
    updated: str  # data dell'ultimo aggiornamento Eurostat
    source_url: str = SOURCE_URL
    net_month: float | None = None  # stima di SearchJob: lordo del mese × 12, in 12 mensilità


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
    year = next(iter(data["dimension"]["time"]["category"]["index"]))
    return _Table(updated=str(data["updated"])[:10], year=int(year), groups=groups)


def _download() -> _Table:
    deadline = time.monotonic() + TIMEOUT
    body = bytearray()
    with httpx.Client(timeout=TIMEOUT, transport=_transport) as client:
        with client.stream("GET", API_URL, params=PARAMS) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                body += chunk
                if len(body) > MAX_BYTES or time.monotonic() > deadline:
                    raise ValueError("risposta troppo grande o troppo lenta")
    return _parse(json.loads(body))


def _table() -> _Table | None:
    """Cache fresca, altrimenti si scarica; senza rete vale la cache scaduta, senza cache nulla."""
    entry = extcache.read("eurostat", TABLE, max_age=MAX_AGE)
    try:
        cached = _Table.model_validate(entry.value) if entry else None
    except ValidationError:
        cached = None
    if cached and entry and entry.fresh:
        return cached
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
    if not code[:1].isdigit():
        return None
    group = f"OC{code[0]}"
    table = _table()
    if not table or not (gross := table.groups.get(group)):
        return None
    net = net_monthly(gross * 12, comune=comune, months=12)
    return ReferencePay(group=group, label=LABELS[group], gross_month=gross, year=table.year, updated=table.updated,
                        net_month=round(net.value) if net else None)
