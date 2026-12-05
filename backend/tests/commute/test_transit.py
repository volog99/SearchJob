"""Tempi con i mezzi da Transitous (piano fonti-mappa F1): solo centroidi arrotondati, tetti, cache 90 giorni, stima."""

import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete

from searchjob.commute import routing, transit
from searchjob.commute.models import RouteCache
from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobPosting

API = settings.API_V1_STR

PLAN = {"itineraries": [{"duration": 2700, "legs": []}, {"duration": 2580, "legs": []}], "direct": []}
NOW = datetime(2026, 12, 9, 15, 0, tzinfo=UTC)  # mercoledì


@pytest.fixture(autouse=True)
def _clean(db: Session, monkeypatch: pytest.MonkeyPatch) -> Generator[list[float]]:
    db.exec(delete(RouteCache))  # type: ignore[call-overload]
    db.commit()
    waits: list[float] = []
    monkeypatch.setattr(routing.settings, "ROUTING_ENABLED", True)
    monkeypatch.setattr(routing, "sleep", lambda _s: None)
    monkeypatch.setattr(transit, "sleep", waits.append)
    monkeypatch.setattr(transit, "clock", lambda: 1000.0)  # orologio fermo: ogni chiamata dopo la prima aspetta
    monkeypatch.setattr(transit, "now", lambda: NOW)
    transit.reset()
    yield waits
    transit.reset()
    db.exec(delete(RouteCache))  # type: ignore[call-overload]
    db.commit()


def _client(seen: list[httpx.Request], body: Any = PLAN, status: int = 200) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if "transitous" not in request.url.host:  # OSRM per la stima di ripiego
            return httpx.Response(200, json={"routes": [{"distance": 15000.0, "duration": 1200.0}]})
        return httpx.Response(status, json=body)
    return httpx.Client(transport=httpx.MockTransport(handler))


def _transit(seen: list[httpx.Request]) -> list[httpx.Request]:
    return [r for r in seen if "transitous" in r.url.host]


def test_shortest_itinerary_saved_then_read_from_cache(db: Session) -> None:
    seen: list[httpx.Request] = []
    r = routing.route(db, "Milano", "Monza", "mezzi", client=_client(seen))
    assert r is not None and r.minutes == 43 and not r.estimate and r.source == "transitous"
    row = db.get(RouteCache, ("F205", "F704", "mezzi"))
    assert row is not None and row.minutes == 43
    again = routing.route(db, "Milano", "Monza", "mezzi", client=_client(seen))
    assert again == r and len(seen) == 1  # dalla cache, nessuna richiesta in più


def test_only_rounded_centroids_user_agent_and_departure_are_sent(db: Session) -> None:
    seen: list[httpx.Request] = []
    routing.route(db, "Milano", "Monza, via Roma 1", "mezzi", client=_client(seen))
    req = _transit(seen)[0]
    assert str(req.url).startswith("https://api.transitous.org/api/v6/plan?")
    assert req.url.params["fromPlace"] == "45.467,9.190" and req.url.params["toPlace"] == "45.584,9.274"
    assert req.url.params["time"] == "2026-12-10T07:00:00Z"  # giovedì alle 8 a Roma (inverno)
    assert set(req.url.params) == {"fromPlace", "toPlace", "time"}
    assert "Roma" not in str(req.url) and "via" not in str(req.url).lower()
    ua = req.headers["User-Agent"]
    assert ua.startswith("SearchJob/") and "(+https://github.com/volog99/SearchJob)" in ua and "@" not in ua


@pytest.mark.parametrize(("now", "expected"), [
    (datetime(2026, 12, 11, 10, 0, tzinfo=UTC), datetime(2026, 12, 14, 7, 0, tzinfo=UTC)),  # venerdì → lunedì
    (datetime(2026, 12, 12, 23, 30, tzinfo=UTC), datetime(2026, 12, 14, 7, 0, tzinfo=UTC)),  # domenica a Roma
    (datetime(2026, 7, 15, 22, 30, tzinfo=UTC), datetime(2026, 7, 17, 6, 0, tzinfo=UTC)),  # già giovedì a Roma, estate
])
def test_departure_is_next_weekday_at_eight_in_rome(now: datetime, expected: datetime) -> None:
    assert transit.departure(now) == expected


def test_error_gives_estimate_not_saved(db: Session) -> None:
    seen: list[httpx.Request] = []
    r = routing.route(db, "Milano", "Monza", "mezzi", client=_client(seen, body={"error": "x"}, status=503))
    assert r is not None and r.estimate and r.source == "osrm"
    assert db.get(RouteCache, ("F205", "F704", "mezzi")) is None
    routing.route(db, "Milano", "Monza", "mezzi", client=_client(seen, status=503))
    assert len(_transit(seen)) == 2  # un errore si riprova alla prossima apertura


@pytest.mark.parametrize("body", [{"itineraries": "x"}, {"itineraries": [{"duration": True}]}, [1, 2],
                                  {"itineraries": [{"duration": -5}, {"duration": 10 ** 9}]}])
def test_untrusted_answer_never_becomes_a_time(db: Session, body: Any) -> None:
    r = routing.route(db, "Milano", "Monza", "mezzi", client=_client([], body=body))
    assert r is not None and r.estimate and db.get(RouteCache, ("F205", "F704", "mezzi")) is None


def test_no_connection_is_remembered_in_memory(db: Session) -> None:
    seen: list[httpx.Request] = []
    empty = {"itineraries": [], "direct": []}
    first = routing.route(db, "Milano", "Monza", "mezzi", client=_client(seen, body=empty))
    second = routing.route(db, "Milano", "Monza", "mezzi", client=_client(seen, body=empty))
    assert first is not None and first.estimate and second == first
    assert len(_transit(seen)) == 1 and db.get(RouteCache, ("F205", "F704", "mezzi")) is None
    assert not routing.needs_computing(db, "Milano", "Monza", "mezzi")  # la stima si legge già col GET


def test_same_town_and_routing_off_never_ask_transitous(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []
    same = routing.route(db, "Milano", "Milano", "mezzi", client=_client(seen))
    assert same is not None and same.estimate and _transit(seen) == []
    monkeypatch.setattr(routing.settings, "ROUTING_ENABLED", False)
    off = routing.route(db, "Milano", "Monza", "mezzi", client=_client(seen))
    assert off is not None and off.estimate and _transit(seen) == []


def test_one_request_per_second_and_daily_cap(db: Session, _clean: list[float],
                                              monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []
    for dest in ("Monza", "Bergamo"):
        routing.route(db, "Milano", dest, "mezzi", client=_client(seen))
    assert _clean == [1.0]
    monkeypatch.setattr(transit, "DAILY_CAP", 3)
    r = routing.route(db, "Milano", "Brescia", "mezzi", client=_client(seen))
    assert r is not None and not r.estimate  # terza richiesta del giorno: ancora nel tetto
    over = routing.route(db, "Milano", "Como", "mezzi", client=_client(seen))
    assert over is not None and over.estimate and len(_transit(seen)) == 3
    assert not routing.needs_computing(db, "Milano", "Como", "mezzi")  # tetto pieno: stima, niente «in attesa»


def test_cap_counts_the_times_saved_in_the_last_24_hours_after_a_restart(db: Session,
                                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    # nelle ultime 24 ore: un'ora fa e 23 ore fa (ieri sul calendario); fuori: 25 ore fa
    for dest, hours in (("F704", 1), ("A794", 23), ("B157", 25)):
        db.add(RouteCache(origin_cc="F205", dest_cc=dest, mode="mezzi", km=1, minutes=40,
                          computed_at=NOW - timedelta(hours=hours)))
    db.commit()
    monkeypatch.setattr(transit, "DAILY_CAP", 3)
    seen: list[httpx.Request] = []
    first = routing.route(db, "Milano", "Como", "mezzi", client=_client(seen))
    assert first is not None and not first.estimate and len(_transit(seen)) == 1  # 2 nel tetto di 3: parte
    second = routing.route(db, "Milano", "Lodi", "mezzi", client=_client(seen))
    assert second is not None and second.estimate and len(_transit(seen)) == 1  # 3 su 3: stima


def test_cap_is_a_rolling_24_hours_in_memory(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(transit, "DAILY_CAP", 1)
    seen: list[httpx.Request] = []
    routing.route(db, "Milano", "Como", "mezzi", client=_client(seen))
    monkeypatch.setattr(transit, "now", lambda: NOW + timedelta(hours=12))  # altro giorno, ma meno di 24 ore
    blocked = routing.route(db, "Milano", "Lodi", "mezzi", client=_client(seen))
    assert blocked is not None and blocked.estimate and len(_transit(seen)) == 1
    monkeypatch.setattr(transit, "now", lambda: NOW + timedelta(hours=25))
    later = routing.route(db, "Milano", "Lodi", "mezzi", client=_client(seen))
    assert later is not None and not later.estimate and len(_transit(seen)) == 2


def test_read_only_never_reaches_the_network(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []
    for mode in ("mezzi", "auto"):
        r = routing.route(db, "Milano", "Monza", mode, client=_client(seen), offline=True)
        assert r is not None and r.estimate
    assert seen == [] and db.get(RouteCache, ("F205", "F704", "mezzi")) is None
    from searchjob.commute import service

    monkeypatch.setattr(routing, "needs_computing", lambda *_a: False)  # anche se il controllo sbagliasse
    monkeypatch.setattr(routing, "make_client", lambda: _client(seen))
    profile = type("P", (), {"preferences": {"zone": "Milano", "commute_mode": "mezzi"}, "sheet": {}})()
    posting = JobPosting.model_validate({"title": "Magazziniere", "comune": "Monza"})
    out = service.commute_for(db, profile, posting, read_only=True)
    assert out.estimate and out.minutes and seen == []


def test_cache_expires_after_ninety_days(db: Session) -> None:
    db.add(RouteCache(origin_cc="F205", dest_cc="F704", mode="mezzi", km=1, minutes=55,
                      computed_at=NOW - timedelta(days=91)))
    db.commit()
    assert routing.needs_computing(db, "Milano", "Monza", "mezzi")
    seen: list[httpx.Request] = []
    r = routing.route(db, "Milano", "Monza", "mezzi", client=_client(seen))
    assert r is not None and r.minutes == 43 and len(_transit(seen)) == 1
    db.expire_all()
    assert db.get(RouteCache, ("F205", "F704", "mezzi")).minutes == 43  # type: ignore[union-attr]


def test_expired_time_is_the_estimate_when_transitous_fails(db: Session) -> None:
    db.add(RouteCache(origin_cc="F205", dest_cc="F704", mode="mezzi", km=1, minutes=55,
                      computed_at=NOW - timedelta(days=91)))
    db.commit()
    r = routing.route(db, "Milano", "Monza", "mezzi", client=_client([], status=500))
    assert r is not None and r.estimate and r.minutes == 55 and r.source == "transitous"


def test_cached_minutes_prefers_transitous_then_estimate(db: Session) -> None:
    db.add(RouteCache(origin_cc="F205", dest_cc="F704", mode="mezzi", km=1, minutes=43.4))
    db.add(RouteCache(origin_cc="F205", dest_cc="A794", mode="auto", km=53.9, minutes=48))
    db.commit()
    minutes = routing.cached_minutes(db, "Milano", {"a": "Monza", "b": "Bergamo", "c": "Brescia"}, "mezzi")
    assert minutes == {"a": 43, "b": round(53.9 / 40 * 60 + 10), "c": None}
    assert routing.cached_minutes(db, "Milano", {"a": "Monza"}, "auto") == {"a": None}  # i mezzi non valgono in auto


def test_api_reads_without_network_and_links_the_sources(
    client: TestClient, superuser_token_headers: dict[str, str], db: Session, monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[httpx.Request] = []
    monkeypatch.setattr(routing, "make_client", lambda: _client(seen))
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Mezzi {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    client.put(f"{API}/profiles/{pid}/preferences", json={"zone": "Milano", "commute_mode": "mezzi"}, headers=h)
    job = Job(profile_id=uuid.UUID(pid), source="manuale", data={"title": "Magazziniere", "comune": "Monza"})
    db.add(job)
    db.commit()
    url = f"{API}/profiles/{pid}/jobs/{job.id}/commute"
    assert client.get(url, headers=h).json()["pending"] is True and seen == []  # la lettura non chiama la rete
    out = client.post(url, headers=h).json()
    assert (out["minutes"], out["estimate"], out["km"]) == (43, False, None)  # km dei mezzi sconosciuti: non mostrati
    assert out["attribution_url"] == "https://transitous.org/sources/" and "OpenStreetMap" in out["attribution"]
    again = client.get(url, headers=h).json()
    assert (again["minutes"], again["pending"]) == (43, False) and len(seen) == 1
    listed = {j["job"]["id"]: j["commute_minutes"] for j in client.get(f"{API}/profiles/{pid}/jobs", headers=h).json()}
    assert listed[str(job.id)] == 43


def test_table_stays_on_osrm_for_transit(db: Session) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"durations": [[0, 2880]], "distances": [[0, 53900]]})

    routing.table(db, "Milano", ["Bergamo"], "mezzi", client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert len(seen) == 1 and "transitous" not in seen[0].url.host
