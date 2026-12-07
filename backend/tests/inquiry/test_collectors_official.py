"""Google Places, GLEIF, VIES (se T7 è unita) e i link ufficiali (spec §5, §7, §12): solo azienda e agenzia, mai il
nome della persona; senza chiave o quota `saltata` con il link; VIES mai chiamato senza T7."""

import json
import threading
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from sqlmodel import Session

from searchjob import jobs
from searchjob.inquiry.collectors import places as places_module
from searchjob.inquiry.collectors.official import OfficialCollector
from searchjob.inquiry.collectors.places import PlacesCollector, SettingsQuota
from searchjob.inquiry.types import Subject
from searchjob.settings.service import get_settings, update_settings
from tests.inquiry.fakes import make_ctx

COMPANY = Subject(kind="azienda", name="Acme Finta S.r.l.", city="Bologna", vat="01234567897")
AGENCY = Subject(kind="agenzia", name="Agenzia Finta")
PERSON = Subject(kind="persona", name="Mario Finto", employer="Acme Finta Srl")
KEY = {"api_key": "chiave-finta", "_id": "id-finto"}
PLACE = {"places": [{
    "displayName": {"text": "Acme Finta"}, "formattedAddress": "Via Inventata 1, 40100 Bologna BO, Italia",
    "rating": 4.1, "userRatingCount": 87, "googleMapsUri": "https://maps.google.com/?cid=1",
    "reviews": [{"text": {"text": f"Recensione numero {i}"}, "rating": 3, "publishTime": "2026-11-0{i}T08:00:00Z",
                 "authorAttribution": {"displayName": "Autore Inventato"}} for i in range(1, 8)]}]}
PLACE["places"][0]["reviews"][0]["googleMapsUri"] = "https://maps.google.com/?cid=1&recensione=1"
GLEIF_RECORDS = {"data": [
    {"id": "LEI0000000000000ALTRO", "attributes": {"entity": {"legalName": {"name": "ACME FINTA BIS HOLDING"}}}},
    {"id": "LEI00000000000000ACME", "attributes": {
        "entity": {"legalName": {"name": "ACME FINTA S.R.L."}, "status": "ACTIVE",
                   "legalAddress": {"city": "BOLOGNA", "country": "IT"}},
        "registration": {"initialRegistrationDate": "2015-03-02T00:00:00Z", "lastUpdateDate": "2026-05-01T00:00:00Z"}}},
]}
PARENT = {"data": {"id": "LEI000000000000PARENT", "attributes": {"entity": {"legalName": {"name": "Gruppo Finto SpA"}}}}}


class Api:
    def __init__(self, answers: dict[str, tuple[int, Any]]) -> None:
        self.answers, self.requests = answers, []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        for part, (status, body) in self.answers.items():
            if part in str(request.url):
                return httpx.Response(status, json=body)
        return httpx.Response(404, json={})

    def text(self) -> str:
        return " ".join(f"{r.url} {r.content.decode(errors='ignore')} {dict(r.headers)}" for r in self.requests)


class Quota:
    def __init__(self, left: int = 10) -> None:
        self.left, self.taken = left, []

    def take(self, key_id: str | None) -> bool:
        if self.left <= 0:
            return False
        self.left -= 1
        self.taken.append(key_id)
        return True


def _ctx(api: Api) -> Any:
    return make_ctx(client=httpx.Client(transport=httpx.MockTransport(api)))


def test_places_without_a_key_is_skipped_with_the_maps_link() -> None:
    api = Api({})
    ctx, _world = _ctx(api)
    evidence, statuses = PlacesCollector(key=lambda: None, quota=Quota()).collect(COMPANY, ctx)
    assert evidence == [] and api.requests == []
    assert statuses[0].status == "saltata" and statuses[0].url.startswith("https://www.google.com/maps/search/")
    assert "Acme+Finta+Bologna" in statuses[0].url


def test_places_with_a_key_sends_only_company_and_city_and_counts_the_quota() -> None:
    api, quota = Api({"places.googleapis.com": (200, PLACE)}), Quota()
    ctx, _world = _ctx(api)
    evidence, statuses = PlacesCollector(key=lambda: KEY, quota=quota).collect(COMPANY, ctx)
    [request] = api.requests
    assert json.loads(request.content)["textQuery"] == "Acme Finta Bologna" and quota.taken == ["id-finto"]
    assert "places.reviews" in request.headers["X-Goog-FieldMask"]
    head = evidence[0]
    assert head.rating == 4.1 and "87 recensioni" in head.excerpt and "Bologna" in head.excerpt
    assert head.category == "clienti" and statuses[0].status == "letta"
    assert all("Autore Inventato" not in e.excerpt + e.title for e in evidence)
    assert sum(e.excerpt.count("Recensione numero") for e in evidence) == 4, "una col suo link e 3 citate"
    assert len(evidence) == 2 and "Recensione numero 1" not in head.excerpt and evidence[1].rating == 3.0


def test_places_quota_over_or_key_refused() -> None:
    api = Api({"places.googleapis.com": (403, {"error": {"status": "PERMISSION_DENIED"}})})
    ctx, _world = _ctx(api)
    _evidence, statuses = PlacesCollector(key=lambda: KEY, quota=Quota(left=0)).collect(COMPANY, ctx)
    assert statuses[0].status == "saltata" and "quota" in statuses[0].detail and api.requests == []
    _evidence, statuses = PlacesCollector(key=lambda: KEY, quota=Quota()).collect(COMPANY, ctx)
    assert statuses[0].status == "errore" and "chiave" in statuses[0].detail


def test_places_quota_is_taken_only_when_the_request_leaves() -> None:
    api, quota = Api({"places.googleapis.com": (200, PLACE)}), Quota()
    ctx, _world = _ctx(api)
    for _ in range(3):  # tetto di pagine del servizio già pieno: la richiesta non parte
        with ctx.limiter.slot("https://places.googleapis.com/v1/places:searchText"):
            pass
    _evidence, statuses = PlacesCollector(key=lambda: KEY, quota=quota).collect(COMPANY, ctx)
    assert statuses[0].status == "saltata" and quota.taken == [] and api.requests == []


def test_places_quota_is_one_step_for_parallel_subjects(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    month = datetime.now(UTC).strftime("%Y-%m")
    before = get_settings(db).places_usage
    update_settings(db, {"places_monthly_cap": 1, "places_usage": {"mese": month, "richieste": 0}}, log=False)
    barrier = threading.Barrier(2, timeout=5)
    real = places_module.get_settings

    def slow_get(session: Session) -> Any:  # entrambi leggono prima di scrivere, se nulla li mette in fila
        found = real(session)
        try:
            barrier.wait(timeout=0.5)
        except threading.BrokenBarrierError:
            pass
        return found

    monkeypatch.setattr(places_module, "get_settings", slow_get)
    results: list[bool] = []
    threads = [threading.Thread(target=lambda: results.append(SettingsQuota().take(None))) for _ in range(2)]
    try:
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        assert sorted(results) == [False, True]
    finally:
        update_settings(db, {"places_monthly_cap": None, "places_usage": before or {}}, log=False)


def test_places_quota_lives_in_the_settings(db: Session) -> None:
    month = datetime.now(UTC).strftime("%Y-%m")
    before = get_settings(db).places_usage
    update_settings(db, {"places_monthly_cap": 2, "places_usage": {"mese": month, "richieste": 1}}, log=False)
    try:
        assert SettingsQuota().take(None) is True
        assert SettingsQuota().take(None) is False
        db.expire_all()
        assert get_settings(db).places_usage["richieste"] == 2
    finally:
        update_settings(db, {"places_monthly_cap": None, "places_usage": before or {}}, log=False)


def test_gleif_keeps_only_the_same_name_and_adds_the_parent() -> None:
    api = Api({"/ultimate-parent": (200, PARENT), "lei-records": (200, GLEIF_RECORDS)})
    ctx, _world = _ctx(api)
    evidence, statuses = OfficialCollector().collect(COMPANY, ctx)
    [ev] = evidence
    assert ev.category == "ufficiali" and "LEI00000000000000ACME" in ev.excerpt and "BOLOGNA" in ev.excerpt
    assert "Gruppo Finto SpA" in ev.excerpt and str(ev.published_at) == "2026-05-01"
    assert {s.site: s.status for s in statuses} == {"registroimprese.it": "saltata", "gleif.org": "letta"}


def test_agency_gets_the_albo_link_and_the_person_nothing() -> None:
    api = Api({"lei-records": (200, {"data": []})})
    ctx, _world = _ctx(api)
    _evidence, statuses = OfficialCollector().collect(AGENCY, ctx)
    albo = next(s for s in statuses if s.site == "politicheattive.lavoro.gov.it")
    assert albo.url == "https://politicheattive.lavoro.gov.it/albi-informatici/" and "Agenzia Finta" in albo.detail
    assert OfficialCollector().collect(PERSON, ctx) == ([], [])
    assert PlacesCollector(key=lambda: KEY, quota=Quota()).collect(PERSON, ctx) == ([], [])
    assert "Finto" not in api.text().replace("Agenzia+Finta", "").replace("Agenzia%20Finta", ""), \
        "il nome della persona non arriva a GLEIF né a Google"


def test_vies_is_never_called_without_t7(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(jobs, "check_vat", raising=False)
    monkeypatch.setitem(jobs._LAZY, "check_vat", "vat_non_ancora_unito")
    api = Api({"lei-records": (200, {"data": []})})
    ctx, _world = _ctx(api)
    _evidence, statuses = OfficialCollector().collect(COMPANY, ctx)
    assert not any("europa.eu" in str(r.url) for r in api.requests)
    assert all(s.site != "ec.europa.eu" for s in statuses)


@pytest.mark.parametrize(("state", "words", "status"), [
    ("iscritta_vies", "iscritta al VIES: ACME FINTA SRL, Bologna", "letta"),
    ("non_iscritta_vies", "in Italia è facoltativo", "letta"),
    ("occupato", None, "errore"),
])
def test_vies_with_t7_is_neutral_when_not_registered(monkeypatch: pytest.MonkeyPatch, state: str,
                                                      words: str | None, status: str) -> None:
    asked: list[str] = []

    def check_vat(vat: str, *, client: httpx.Client | None = None) -> Any:
        asked.append(vat)
        return SimpleNamespace(status=state, name="ACME FINTA SRL", city="Bologna", checked_at=datetime(2026, 12, 1, tzinfo=UTC))

    monkeypatch.setattr(jobs, "check_vat", check_vat, raising=False)
    ctx, _world = _ctx(Api({"lei-records": (200, {"data": []})}))
    evidence, statuses = OfficialCollector().collect(COMPANY, ctx)
    assert asked == ["01234567897"]
    assert next(s for s in statuses if s.site == "ec.europa.eu").status == status
    if words:
        [ev] = evidence
        assert words in ev.excerpt and "01234567897" in ev.excerpt and "truff" not in ev.excerpt.lower()
    else:
        assert evidence == []
