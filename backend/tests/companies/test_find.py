import json
import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlmodel import Session, delete, select

from searchjob.companies.dedup import dedup, normalize_name
from searchjob.companies.find import MissingInput, find_companies
from searchjob.companies.finders import osm, places
from searchjob.companies.models import CompanyCandidate
from searchjob.companies.sectors import sectors_for
from searchjob.jobs import websearch
from searchjob.jobs.websearch import WebResult
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings import places_quota
from searchjob.settings.models import AppSettings

FIX = Path(__file__).parents[1] / "fixtures" / "companies"
OVERPASS = json.loads((FIX / "overpass.json").read_text())
PLACES = json.loads((FIX / "places.json").read_text())


class _Web:
    def __init__(self, results: list[WebResult] | None = None, fail: bool = False) -> None:
        self.results, self.fail, self.queries = results or [], fail, []

    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
        self.queries.append(query)
        if self.fail:
            raise RuntimeError("ricerca giù")
        return self.results


@pytest.fixture
def profile(db: Session) -> Profile:
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Az {uuid.uuid4().hex[:12]}",
                preferences={"roles_wanted": ["Magazziniere"], "zone": "Bergamo", "radius_km": 10})
    db.add(p)
    db.commit()
    return p


def _client(calls: list[str], overpass_fail: bool = False) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if request.url.host == "overpass-api.de":
            return httpx.Response(504) if overpass_fail else httpx.Response(200, json=OVERPASS)
        if request.url.host == "places.googleapis.com":
            assert request.headers["x-goog-fieldmask"] == "places.id,places.displayName"  # niente SKU Enterprise
            return httpx.Response(200, json=PLACES)
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_sectors_from_roles(profile: Profile) -> None:
    assert [s.key for s in sectors_for(profile)] == ["logistica"]


def test_same_company_from_three_sources(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(websearch, "get_backend", lambda: _Web([WebResult(
        url="https://www.dittafinta.it/chi-siamo", title="Ditta Finta Srl - Logistica a Bergamo")]))
    monkeypatch.setattr(places, "api_key", lambda: "chiave-finta")
    calls: list[str] = []
    result = find_companies(db, profile, client=_client(calls))
    ditta = [c for c in result.candidates if "ditta" in normalize_name(c.name)]
    assert len(ditta) == 1
    assert set(ditta[0].found_by) == {"osm", "places", "web"}
    assert ditta[0].domain == "dittafinta.it" and ditta[0].place_id == "ChIJditta"
    assert ditta[0].municipality == "Bergamo"
    assert any(c.name == "Magazzini Bianchi SNC" for c in result.candidates)
    assert all(c.name or c.place_id for c in result.candidates)  # senza nome (OSM id 3) scartata
    assert "© OpenStreetMap contributors" in result.attribution


def test_places_only_place_id_stored(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(websearch, "get_backend", lambda: _Web())
    monkeypatch.setattr(places, "api_key", lambda: "chiave-finta")
    result = find_companies(db, profile, client=_client([]))
    unmatched = next(c for c in result.candidates if c.place_id == "ChIJaltra")
    assert unmatched.name == "" and unmatched.found_by == ["places"]  # i contenuti di Places non si salvano


def test_places_quota_exhausted_no_call(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.settings.service import update_settings

    monkeypatch.setattr(websearch, "get_backend", lambda: _Web())
    monkeypatch.setattr(places, "api_key", lambda: "chiave-finta")
    update_settings(db, {"places_monthly_cap": 10, "places_usage": {"mese": places_quota.this_month(), "richieste": 10}})
    calls: list[str] = []
    result = find_companies(db, profile, client=_client(calls))
    assert not any("places.googleapis.com" in c for c in calls)
    assert any("quota" in w.lower() for w in result.warnings)


def test_sources_down_continue(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(websearch, "get_backend", lambda: _Web(fail=True))
    monkeypatch.setattr(places, "api_key", lambda: None)
    result = find_companies(db, profile, client=_client([], overpass_fail=True))
    assert result.candidates == [] and len(result.warnings) >= 2


def test_missing_role_or_town(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    empty = Profile(owner_id=owner.id, name=f"Vuoto {uuid.uuid4().hex[:12]}")
    db.add(empty)
    db.commit()
    with pytest.raises(MissingInput, match="settore"):
        find_companies(db, empty, client=_client([]))
    monkeypatch.setattr(websearch, "get_backend", lambda: _Web())
    monkeypatch.setattr(places, "api_key", lambda: None)
    result = find_companies(db, empty, sector="logistica", comune="Bergamo", client=_client([]))
    assert result.candidates


def test_dedup_by_name_and_domain() -> None:
    def cand(name: str, **kw: Any) -> CompanyCandidate:
        return CompanyCandidate(name=name, found_by=[kw.pop("src", "web")], **kw)

    merged = dedup([cand("Ditta Finta S.r.l.", src="osm", municipality="Bergamo"),
                    cand("DITTA FINTA SRL", domain="dittafinta.it"),
                    cand("Altra cosa", domain="dittafinta.it"),  # stesso dominio
                    cand("Ditta Fintissima Spa", municipality="Milano")])
    assert len(merged) == 2
    assert normalize_name("Soc. Coop. Lavoro S.c.a.r.l.") == "lavoro"
    assert osm.ATTRIBUTION == "© OpenStreetMap contributors"


def test_same_name_other_town_is_another_company() -> None:
    a = CompanyCandidate(name="Bar Centrale", municipality="Bergamo", found_by=["osm"])
    b = CompanyCandidate(name="Bar Centrale", municipality="Milano", found_by=["osm"])
    assert len(dedup([a, b])) == 2


def test_auto_find_every_30_days(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import UTC, datetime, timedelta

    from searchjob.companies import auto_find as auto
    from searchjob.companies import find as find_mod
    from searchjob.settings.service import update_settings

    monkeypatch.setattr(websearch, "get_backend", lambda: _Web())
    monkeypatch.setattr(places, "api_key", lambda: None)
    monkeypatch.setattr(auto, "find_companies", lambda s, p, r: find_mod.find_companies(s, p, r, client=_client([])))
    now = datetime(2026, 11, 9, tzinfo=UTC)
    assert auto.auto_find(db, now) == 0  # spento di default
    update_settings(db, {"spont_auto_find": True})
    assert auto.auto_find(db, now) > 0
    assert auto.auto_find(db, now + timedelta(days=10)) == 0  # non prima di 30 giorni


def test_places_quota_is_one_counter_for_companies_and_inquiry(db: Session, profile: Profile,
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    """Le richieste dell'indagine online e quelle delle aziende spontanee sommano sullo stesso conteggio."""
    from searchjob.inquiry.collectors.places import SettingsQuota
    from searchjob.settings.service import get_settings, update_settings

    monkeypatch.setattr(websearch, "get_backend", lambda: _Web())
    monkeypatch.setattr(places, "api_key", lambda: "chiave-finta")
    update_settings(db, {"places_monthly_cap": 100, "places_usage": {}}, log=False)
    assert SettingsQuota().take(None) is True  # una richiesta dell'indagine
    calls: list[str] = []
    find_companies(db, profile, client=_client(calls))
    sent = sum("places.googleapis.com" in c for c in calls)
    assert sent >= 1
    db.expire_all()
    assert get_settings(db).places_usage["richieste"] == 1 + sent
    update_settings(db, {"places_monthly_cap": 1 + sent, "places_usage": {"mese": places_quota.this_month(),
                                                                          "richieste": 1 + sent}}, log=False)
    assert SettingsQuota().take(None) is False  # il tetto è uno solo
