"""Prezzi medi nazionali dei carburanti dal Ministero dell'Ambiente e della Sicurezza Energetica (MASE).

Rilevazione settimanale, CSV pubblico: https://sisen.mase.gov.it (prezzi in € per 1000 litri, metano per 1000 kg,
numeri all'italiana). Si scarica al massimo una volta a settimana; se il servizio non risponde restano i prezzi vecchi.
Nessun dato dell'utente esce: è una semplice richiesta del file."""

import csv
import io
import time
from datetime import UTC, date, datetime, timedelta

import httpx
from pydantic import BaseModel
from sqlmodel import Session

from searchjob.commute.models import FuelPrice

URL = "https://sisen.mase.gov.it/dgsaie/api/v1/weekly-prices/report/export?format=CSV&lang=it"
SOURCE = "MASE, prezzi medi settimanali"
COLUMNS = {"benzina": "BENZINA", "gasolio": "GASOLIO_AUTO", "gpl": "GPL", "metano": "METANO"}
EVERY = timedelta(days=7)
_last_poll = 0.0


class FuelAverage(BaseModel):
    fuel: str
    price: float
    week: date
    source: str = SOURCE


def _number(text: str) -> float | None:
    text = (text or "").strip().replace(".", "").replace(",", ".")
    try:
        return float(text) if text else None
    except ValueError:
        return None


def parse(content: bytes) -> tuple[date, dict[str, float]]:
    """Ultima settimana con tutti i valori: (data, {carburante: € al litro o al kg})."""
    rows = list(csv.DictReader(io.StringIO(content.decode("iso-8859-1"))))
    for row in reversed(rows):
        values = {fuel: _number(row.get(col, "")) for fuel, col in COLUMNS.items()}
        if all(v is not None for v in values.values()):
            return date.fromisoformat(row["DATA_RILEVAZIONE"]), {k: round(v / 1000, 3) for k, v in values.items()}  # type: ignore[operator]
    raise ValueError("Nessuna rilevazione completa nel file MASE")


def refresh(session: Session, *, now: datetime | None = None, client: httpx.Client | None = None) -> bool:
    """Scarica i prezzi se gli ultimi hanno più di 7 giorni. True se li ha aggiornati."""
    now = now or datetime.now(UTC)
    current = session.get(FuelPrice, "benzina")
    if current is not None:
        fetched = current.fetched_at if current.fetched_at.tzinfo else current.fetched_at.replace(tzinfo=UTC)
        if now - fetched < EVERY:
            return False
    own = client is None
    client = client or httpx.Client(timeout=30, headers={"User-Agent": "SearchJob/1.0 (uso personale)"})
    try:
        resp = client.get(URL)
        resp.raise_for_status()
        week, prices = parse(resp.content)
    except (httpx.HTTPError, ValueError, KeyError):
        return False  # servizio non raggiungibile o file cambiato: restano i prezzi vecchi
    finally:
        if own:
            client.close()
    for fuel, price in prices.items():
        row = session.get(FuelPrice, fuel) or FuelPrice(fuel=fuel, price=price, week=week)
        row.price, row.week, row.fetched_at = price, week, now
        session.add(row)
    session.commit()
    return True


def average(session: Session, fuel: str | None) -> FuelAverage | None:
    row = session.get(FuelPrice, fuel or "benzina")
    return FuelAverage(fuel=row.fuel, price=row.price, week=row.week) if row else None


def poll_fuel() -> None:
    """Dal worker: controlla una volta al giorno se è uscita la rilevazione nuova (il download è settimanale)."""
    global _last_poll
    if _last_poll and time.monotonic() - _last_poll < 86_400:
        return
    _last_poll = time.monotonic()
    from searchjob.core.db import engine

    with Session(engine) as session:
        refresh(session)


def _register() -> None:
    from searchjob.core import tasks
    from searchjob.core.config import settings

    if settings.SCHEDULE_SEARCH and settings.ROUTING_ENABLED:  # niente rete negli E2E e nei test
        tasks.register_periodic(poll_fuel)


_register()
