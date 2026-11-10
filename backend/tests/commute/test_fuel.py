"""Prezzo medio nazionale dei carburanti dal MASE (settimanale): suggerito quando il prezzo nelle Preferenze è vuoto."""

from collections.abc import Generator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlmodel import Session, delete

from searchjob.commute import fuel
from searchjob.commute.models import FuelPrice
from searchjob.commute.routing import Route
from searchjob.commute.service import monthly_cost
from searchjob.profiles.preferences import Preferences

CSV = (Path(__file__).parents[1] / "fixtures" / "mase_prezzi_settimanali.csv").read_bytes()


@pytest.fixture(autouse=True)
def _clean(db: Session) -> Generator[None]:
    db.exec(delete(FuelPrice))  # type: ignore[call-overload]
    db.commit()
    yield
    db.exec(delete(FuelPrice))  # type: ignore[call-overload]
    db.commit()


def _client(calls: list[str]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, content=CSV, headers={"content-type": "text/csv"})
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_parse_last_week_in_euro_per_litre() -> None:
    week, prices = fuel.parse(CSV)
    assert week == date(2026, 11, 2)
    assert prices == {"benzina": 2.001, "gasolio": 2.238, "gpl": 0.79, "metano": 1.88}


def test_refresh_once_a_week_and_used_when_price_is_empty(db: Session) -> None:
    calls: list[str] = []
    now = datetime(2026, 11, 10, 9, tzinfo=UTC)
    assert fuel.refresh(db, now=now, client=_client(calls)) is True
    assert fuel.refresh(db, now=now + timedelta(days=3), client=_client(calls)) is False  # già aggiornato
    assert len(calls) == 1
    avg = fuel.average(db, "gasolio")
    assert avg is not None and avg.price == 2.238 and avg.week == date(2026, 11, 2)
    car = Route(km=18, minutes=25, estimate=False, mode="auto")
    prefs = Preferences(fuel_per_100km=6, fuel_type="gasolio")
    assert monthly_cost(car, prefs, fuel_avg=avg.price) == pytest.approx(18 * 2 * 21 * 0.06 * 2.238, abs=0.01)
    prefs.fuel_price = 1.5  # il prezzo scritto a mano vince
    assert monthly_cost(car, prefs, fuel_avg=avg.price) == pytest.approx(18 * 2 * 21 * 0.06 * 1.5, abs=0.01)


def test_unreachable_service_keeps_old_prices(db: Session) -> None:
    fuel.refresh(db, now=datetime(2026, 11, 10, tzinfo=UTC), client=_client([]))
    down = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    assert fuel.refresh(db, now=datetime(2026, 11, 20, tzinfo=UTC), client=down) is False
    assert fuel.average(db, "benzina").price == 2.001  # type: ignore[union-attr]
    assert fuel.average(db, "elettrico") is None
