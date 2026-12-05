"""Guardie del tetto di Transitous: il filtro delle 24 ore nella query dei tempi salvati e i due lock."""

import threading
from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, delete

from searchjob.commute import routing, transit
from searchjob.commute.models import RouteCache

NOW = datetime(2026, 12, 9, 15, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _clean(monkeypatch: pytest.MonkeyPatch) -> Generator[None]:
    monkeypatch.setattr(transit, "now", lambda: NOW)
    transit.reset()
    yield
    transit.reset()


def test_saved_times_query_keeps_only_the_last_24_hours(db: Session) -> None:
    # senza il filtro nella query il conteggio in memoria darebbe lo stesso risultato: si guarda la query
    db.exec(delete(RouteCache))  # type: ignore[call-overload]
    for dest, mode, hours in (("F704", "mezzi", 23), ("B157", "mezzi", 25), ("A794", "auto", 1)):
        db.add(RouteCache(origin_cc="F205", dest_cc=dest, mode=mode, km=1, minutes=40,
                          computed_at=NOW - timedelta(hours=hours)))
    db.commit()
    found = routing._transit_saved_recently(db)
    db.exec(delete(RouteCache))  # type: ignore[call-overload]
    db.commit()
    assert [s.replace(tzinfo=None) for s in found] == [(NOW - timedelta(hours=23)).replace(tzinfo=None)]


def test_second_request_waits_for_the_cap_count(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(transit, "DAILY_CAP", 1)
    inside, release = threading.Event(), threading.Event()

    def saved() -> list[datetime]:  # lenta: la seconda richiesta arriva mentre il conteggio non è finito
        inside.set()
        release.wait(5)
        return [NOW - timedelta(hours=1)]  # il tetto è già pieno

    got: list[bool] = []
    first = threading.Thread(target=lambda: got.append(transit.take_slot(saved)))
    second = threading.Thread(target=lambda: got.append(transit.take_slot(saved)))
    first.start()
    assert inside.wait(5)
    second.start()
    second.join(0.3)  # con il lock resta ferma; senza, prende un posto prima che il conteggio sia letto
    blocked = second.is_alive()
    release.set()
    first.join(5)
    second.join(5)
    assert blocked and got == [False, False]


def test_second_request_does_not_overlap_the_one_second_gap(monkeypatch: pytest.MonkeyPatch) -> None:
    inside, release, overlapped = threading.Event(), threading.Event(), threading.Event()

    def sleep(_seconds: float) -> None:
        if inside.is_set():
            overlapped.set()
            return
        inside.set()
        release.wait(5)

    monkeypatch.setattr(transit, "sleep", sleep)
    monkeypatch.setattr(transit, "clock", lambda: 1000.0)
    transit._throttle()  # la prima in assoluto non aspetta
    first, second = (threading.Thread(target=transit._throttle) for _ in range(2))
    first.start()
    assert inside.wait(5)
    second.start()
    early = overlapped.wait(0.3)
    release.set()
    first.join(5)
    second.join(5)
    assert not early and overlapped.is_set()  # la seconda aspetta il suo turno, dopo la prima
