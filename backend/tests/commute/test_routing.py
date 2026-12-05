"""Tragitto su strada con OSRM (spec Tragitto reale §2, §6): cache, 1 richiesta al secondo, ripiego «stima»."""

from collections.abc import Generator

import httpx
import pytest
from sqlmodel import Session, delete

from searchjob.commute import routing, transit
from searchjob.commute.models import RouteCache
from searchjob.jobs.geo import resolve_comune

OSRM = {"code": "Ok", "routes": [{"distance": 53900.0, "duration": 2880.0}]}


@pytest.fixture(autouse=True)
def _clean(db: Session, monkeypatch: pytest.MonkeyPatch) -> Generator[list[float]]:
    db.exec(delete(RouteCache))  # type: ignore[call-overload]
    db.commit()
    waits: list[float] = []
    monkeypatch.setattr(routing.settings, "ROUTING_ENABLED", True)  # server finto: il conftest la spegne
    monkeypatch.setattr(routing, "sleep", waits.append)
    monkeypatch.setattr(routing, "clock", lambda: 1000.0)  # orologio fermo: ogni chiamata dopo la prima aspetta
    routing._last_request = 0.0
    monkeypatch.setattr(transit, "sleep", lambda _s: None)
    transit.reset()
    yield waits
    transit.reset()
    db.exec(delete(RouteCache))  # type: ignore[call-overload]
    db.commit()


def _client(seen: list[httpx.Request], status: int = 200) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, json=OSRM if status == 200 else {"code": "TooBig"})
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_route_from_osrm_then_from_cache(db: Session) -> None:
    seen: list[httpx.Request] = []
    r = routing.route(db, "Milano", "Bergamo", "auto", client=_client(seen))
    assert r is not None and r.km == pytest.approx(53.9) and r.minutes == 48 and not r.estimate
    assert "/routed-car/route/v1/driving/9.1903,45.4668;9.6684,45.6944" in str(seen[0].url)
    again = routing.route(db, "Milano", "Bergamo", "auto", client=_client(seen))
    assert again == r and len(seen) == 1  # seconda volta dalla cache


def test_only_municipality_coordinates_are_sent(db: Session) -> None:
    seen: list[httpx.Request] = []
    routing.route(db, "Milano", "Bergamo, via Roma 1", "bici", client=_client(seen))
    url = str(seen[0].url)
    assert "/routed-bike/" in url and "Roma" not in url and "via" not in url.lower()


def test_one_request_per_second(db: Session, _clean: list[float]) -> None:
    seen: list[httpx.Request] = []
    for dest in ("Bergamo", "Brescia", "Monza"):
        routing.route(db, "Milano", dest, "auto", client=_client(seen))
    assert _clean == [1.0, 1.0]


def test_fallback_is_an_estimate_and_not_cached(db: Session) -> None:
    seen: list[httpx.Request] = []
    r = routing.route(db, "Milano", "Bergamo", "auto", client=_client(seen, status=429))
    assert r is not None and r.estimate and 55 < r.km < 60  # linea d'aria × 1,3
    assert db.get(RouteCache, ("F205", "A794", "auto")) is None


def test_transit_without_an_answer_from_transitous_is_an_estimate(db: Session) -> None:
    r = routing.route(db, "Milano", "Bergamo", "mezzi", client=_client([]))  # risposta OSRM: niente itinerari
    assert r is not None and r.estimate and r.minutes == round(53.9 / 40 * 60 + 10)


def test_unknown_or_ambiguous_municipality_gives_none(db: Session) -> None:
    assert routing.route(db, "Milano", "Comune Inventato", "auto", client=_client([])) is None
    assert resolve_comune("Castro") is None  # Castro (BG) e Castro (LE)
    assert resolve_comune("Castro (BG)")["cc"] is not None  # type: ignore[index]
    assert routing.route(db, None, "Bergamo", "auto", client=_client([])) is None


def test_table_saves_many_destinations_with_one_request(db: Session) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"code": "Ok", "durations": [[0, 2880, 1200, None]],
                                         "distances": [[0, 53900, 15000, None]]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    saved = routing.table(db, "Milano", ["Bergamo", "Monza", "Comune Inventato", "Brescia", "Bergamo"], "auto",
                          client=client)
    assert saved == 2 and len(seen) == 1 and "/table/v1/driving/" in str(seen[0].url)
    minutes = routing.cached_minutes(db, "Milano", {"a": "Bergamo", "b": "Monza", "c": "Brescia"}, "auto")
    assert minutes == {"a": 48, "b": 20, "c": None}
    assert routing.cached_minutes(db, "Milano", {"a": "Bergamo"}, "mezzi")["a"] == round(53.9 / 40 * 60 + 10)
    assert routing.table(db, "Milano", ["Bergamo", "Monza"], "auto", client=client) == 0  # già in cache
    assert len(seen) == 1
