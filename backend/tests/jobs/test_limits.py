from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.core.audit import Audit
from searchjob.core.config import settings
from searchjob.jobs import limits as limits_mod
from searchjob.jobs import webpolicy
from searchjob.jobs.limits import Limits, api_catalog, blocked_portals, limits
from searchjob.settings.models import AppSettings

API = f"{settings.API_V1_STR}/settings/sources-limits"


@pytest.fixture(autouse=True)
def _reset(db: Session) -> Any:
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.commit()
    yield
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.commit()


def test_empty_settings_list_of_portals_starts_off(db: Session) -> None:
    assert limits(db) == Limits(moderate_rate=True, confirm_cost=True, respect_robots=True, blocked_list=False)
    assert not webpolicy.never_read("https://it.indeed.com/viewjob?jk=1", limits(db))  # spenta: sblocca tutto
    assert webpolicy.never_read("https://www.linkedin.com/jobs/1", limits(db))  # i portali «sempre» e la rete privata no


def test_sensitive_switch_off_needs_confirmation(client: TestClient, superuser_token_headers: dict[str, str],
                                                db: Session) -> None:
    r = client.put(API, headers=superuser_token_headers, json={"respect_robots": False})
    assert r.status_code == 409
    assert "termini" in r.json()["detail"]
    assert limits(db).respect_robots is True


def test_confirmed_switch_off_writes_audit(client: TestClient, superuser_token_headers: dict[str, str],
                                           db: Session) -> None:
    before = len(db.exec(select(Audit).where(Audit.what == "interruttore")).all())
    r = client.put(API, headers=superuser_token_headers, json={"respect_robots": False, "conferma": True})
    assert r.status_code == 200 and r.json()["respect_robots"] is False
    rows = db.exec(select(Audit).where(Audit.what == "interruttore")).all()
    assert len(rows) == before + 1
    assert rows[-1].detail == {"interruttore": "respect_robots", "valore": False}
    db.expire_all()
    assert limits(db).respect_robots is False


def test_free_switch_needs_no_confirmation(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    r = client.put(API, headers=superuser_token_headers, json={"moderate_rate": False, "confirm_cost": False})
    assert r.status_code == 200
    assert r.json()["moderate_rate"] is False and r.json()["confirm_cost"] is False


def test_switching_back_on_needs_no_confirmation(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    client.put(API, headers=superuser_token_headers, json={"respect_robots": False, "conferma": True})
    r = client.put(API, headers=superuser_token_headers, json={"respect_robots": True})
    assert r.status_code == 200 and r.json()["respect_robots"] is True


def test_list_of_portals_is_a_free_choice_both_ways(client: TestClient, superuser_token_headers: dict[str, str],
                                                   db: Session) -> None:
    r = client.put(API, headers=superuser_token_headers, json={"blocked_list": True})
    assert r.status_code == 200 and r.json()["blocked_list"] is True  # accenderla non chiede nulla
    assert webpolicy.never_read("https://it.indeed.com/viewjob?jk=1", limits(db))
    r = client.put(API, headers=superuser_token_headers, json={"blocked_list": False})
    assert r.status_code == 200 and r.json()["blocked_list"] is False  # e nemmeno spegnerla


def test_pace_is_adjustable_per_site_and_checked(client: TestClient, superuser_token_headers: dict[str, str],
                                                db: Session) -> None:
    assert client.get(API, headers=superuser_token_headers).json()["request_pace_seconds"] == 2.0
    r = client.put(API, headers=superuser_token_headers,
                   json={"request_pace_seconds": 5, "site_pace": {"https://www.Indeed.com/jobs": 9, "esempio.it": 0}})
    assert r.status_code == 200 and r.json()["site_pace"] == {"indeed.com": 9, "esempio.it": 0}
    assert limits(db).request_pace_seconds == 5 and limits(db).site_pace["indeed.com"] == 9
    for bad in ({"request_pace_seconds": -1}, {"request_pace_seconds": 999}, {"site_pace": {"": 3}},
                {"site_pace": {"a.it": 500}}):
        assert client.put(API, headers=superuser_token_headers, json=bad).status_code == 422


def test_search_round_applies_the_pace_to_the_limiters(db: Session) -> None:
    from searchjob.jobs.sources import jsonld
    from searchjob.jobs.sources.jobspy import indeed

    limits_mod.update_limits(db, {"request_pace_seconds": 4.0, "site_pace": {"indeed.com": 7.0}},
                             who="test", confirm=False)
    try:
        with limits_mod.search_round(db):
            assert jsonld.limiter.interval == 4.0 and indeed.limiter.interval == 4.0
            assert indeed.limiter._interval("apis.indeed.com") == 7.0 and jsonld.limiter._interval("altro.it") == 4.0
    finally:
        for limiter in (jsonld.limiter, indeed.limiter):
            limiter.set_pace(2.0)


def test_normal_user_cannot_change(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    r = client.put(API, headers=normal_user_token_headers, json={"moderate_rate": False})
    assert r.status_code == 403


def test_blocked_list_switch_controls_portals() -> None:
    off = Limits(blocked_list=False)
    assert webpolicy.never_read("https://it.indeed.com/viewjob?jk=1")
    assert not webpolicy.never_read("https://it.indeed.com/viewjob?jk=1", off)
    # vietati in ogni caso, anche con la lista spenta
    for url in ("https://www.linkedin.com/jobs/1", "https://it.trustpilot.com/review/x",
                "https://www.paginegialle.it/x", "https://www.registroimprese.it/x", "https://siisl.lavoro.gov.it/x"):
        assert webpolicy.never_read(url, off), url


def test_private_network_blocked_with_everything_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", False)
    off = Limits(moderate_rate=False, confirm_cost=False, respect_robots=False, blocked_list=False)
    assert webpolicy.never_read("http://192.168.1.1/admin", off)
    assert webpolicy.never_read("http://localhost:8000/", off)


def test_blocked_portals_have_email_guide() -> None:
    data = blocked_portals()
    assert {"linkedin.com", "siisl.lavoro.gov.it"} <= set(data["sempre"])
    assert data["lista"]
    for portal in data["lista"]:
        assert portal["dominio"] and portal["avviso_email"]


def test_api_catalog_entries_are_well_formed() -> None:
    catalog = api_catalog()
    assert {"greenhouse", "lever", "ashby", "workable", "recruitee", "eures"} <= set(catalog)
    for name, entry in catalog.items():
        assert entry["url"].startswith("https://"), name
        assert "titolo" in entry["campi"], name
    assert limits_mod.api_catalog() is catalog  # letto una volta sola


def test_fetch_page_skips_robots_only_when_switched_off(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    from searchjob.jobs.manual import fetch_page
    from searchjob.jobs.sources import jsonld

    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    routes = {"https://chiuso.it/robots.txt": httpx.Response(200, text="User-agent: *\nDisallow: /"),
              "https://chiuso.it/lavora": httpx.Response(200, text="pagina")}
    client = httpx.Client(transport=httpx.MockTransport(lambda r: routes.get(str(r.url), httpx.Response(404))))
    with pytest.raises(PermissionError):
        fetch_page("https://chiuso.it/lavora", client)
    assert fetch_page("https://chiuso.it/lavora", client, respect_robots=False) == "pagina"
