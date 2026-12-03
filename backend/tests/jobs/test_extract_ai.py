import json
import uuid

import httpx
import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, fetch_source, get_adapter, jsonld
from searchjob.jobs.sources.extract_ai import extract_postings
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

PAGE = """<html><body><h1>Lavora con noi</h1>
<div><h2>Magazziniere</h2><p>Sede di Bergamo, turni. Scrivi a selezione@agenzia-finta.it</p></div>
<div><h2>Addetto pulizie</h2><p>Part-time a Treviglio</p></div></body></html>"""
URL = "https://agenzia-finta.it/offerte"
ANSWER = {"postings": [
    {"title": "Magazziniere", "company": "Agenzia Finta", "location": "Bergamo", "description": "Turni",
     "url": None, "apply_email": "selezione@agenzia-finta.it"},
    {"title": "Astronauta", "company": None, "location": None, "description": None, "url": None, "apply_email": None},
    {"title": "Addetto pulizie", "company": None, "location": "Treviglio", "description": None,
     "url": "https://altro-sito.it/x", "apply_email": None}]}


@pytest.fixture()
def profile(db: Session, monkeypatch: pytest.MonkeyPatch) -> Profile:
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Estr {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _client() -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, text=PAGE) if str(r.url) == URL else httpx.Response(404)))


def test_extracts_and_keeps_only_postings_present_in_page(db: Session, profile: Profile,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeProvider([json.dumps(ANSWER)])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    jobs = extract_postings(db, profile.id, PAGE, URL)
    assert [j.title for j in jobs] == ["Magazziniere"]
    job = jobs[0]
    assert job.apply_email == "selezione@agenzia-finta.it" and job.apply_channel == "email"
    assert job.external_id and job.external_id.startswith("jsonld:agenzia-finta.it:ai:")
    assert job.url is None and job.apply_url == URL
    assert len(json.loads(fake.calls[0]["messages"][0]["content"])["testo"]) <= 12000


def test_unstructured_source_now_returns_jobs(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps(ANSWER)]))
    source = Source(profile_id=profile.id, kind="jsonld", config={"url": URL, "non_strutturata": True})
    jobs = get_adapter("jsonld").fetch(source, SearchQuery(), client=_client())
    assert [j.title for j in jobs] == ["Magazziniere"]


def test_ai_down_sets_source_error(db: Session, profile: Profile) -> None:
    source = Source(profile_id=profile.id, kind="jsonld", config={"url": URL, "non_strutturata": True})
    db.add(source)
    db.commit()
    assert fetch_source(db, source, SearchQuery(), _client()) == []
    assert source.status == "errore" and source.last_error


def test_same_title_different_places_not_merged(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    """B17: due annunci con lo stesso titolo in luoghi diversi hanno chiavi diverse."""
    page = "<h2>Magazziniere</h2><p>Bergamo</p><h2>Magazziniere</h2><p>Treviglio</p>"
    answer = {"postings": [{"title": "Magazziniere", "company": None, "location": loc, "description": None,
                            "url": None, "apply_email": None} for loc in ("Bergamo", "Treviglio")]}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([json.dumps(answer)]))
    jobs = extract_postings(db, profile.id, page, URL)
    assert len(jobs) == 2 and jobs[0].external_id != jobs[1].external_id
