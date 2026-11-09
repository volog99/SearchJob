import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.jobs import discovery, esco, websearch
from searchjob.jobs.models import Source
from searchjob.jobs.sources import jsonld
from searchjob.jobs.websearch import WebResult
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

PAGES = Path(__file__).parents[1] / "fixtures" / "pages"
ROUTES: dict[str, tuple[int, str]] = {
    "https://acme.it/lavora-con-noi": (200, (PAGES / "annuncio_jsonld.html").read_text()),
    "https://agenzia.it/offerte": (200, "<html><body><h1>Offerte</h1><p>Magazziniere a Bergamo</p></body></html>"),
    "https://blog.it/come-trovare-lavoro": (200, "<html><body><p>Dieci consigli per il colloquio</p></body></html>"),
    "https://privato.it/robots.txt": (200, "User-agent: *\nDisallow: /"),
    "https://privato.it/carriere": (200, "<html>segreto</html>"),
    "https://rinvio.it/lavora": (200, '<html><a href="https://rinvio.intervieweb.it/it/career">Posizioni</a></html>'),
}


def _client() -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        code, body = ROUTES.get(str(request.url), (404, ""))
        return httpx.Response(code, text=body)
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture()
def profile(db: Session, monkeypatch: pytest.MonkeyPatch) -> Profile:
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name="Scoperta",
                preferences={"roles_wanted": ["Magazziniere"], "zone": "Bergamo", "sectors_wanted": ["Logistica"]})
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _ai(monkeypatch: pytest.MonkeyPatch, answers: list[dict[str, Any]]) -> FakeProvider:
    fake = FakeProvider([json.dumps(a) for a in answers])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def test_queries_from_profile_and_esco(profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(esco, "ESCO_DIR", Path(__file__).parents[1] / "fixtures" / "esco")
    esco.load_index.cache_clear()
    try:
        queries = discovery.discovery_queries(profile)
    finally:
        esco.load_index.cache_clear()
    assert len(queries) <= 12 and len(set(queries)) == len(queries)
    assert "site:intervieweb.it Magazziniere Bergamo" in queries
    assert '"lavora con noi" Logistica Bergamo' in queries
    assert any("addetto al magazzino" in q for q in queries)
    assert any("centro per l'impiego" in q.lower() for q in queries)


def test_empty_profile_still_generates_queries(db: Session) -> None:
    owner = db.exec(select(User)).first()
    queries = discovery.discovery_queries(Profile(owner_id=owner.id, name="Vuoto"))  # type: ignore[union-attr]
    assert 3 <= len(queries) <= 12 and all(q.strip() for q in queries)


def test_ats_url_classified_without_ai(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _ai(monkeypatch, [])
    found = discovery.classify_url("https://jobs.lever.co/acmefinta", _client(), session=db, profile=profile)
    assert found and found.kind == "ats" and found.config["vendor"] == "lever" and fake.calls == []
    linked = discovery.classify_url("https://rinvio.it/lavora", _client(), session=db, profile=profile)
    assert linked and linked.kind == "ats" and linked.config["tenant"] == "rinvio" and fake.calls == []


def test_jsonld_page_classified_without_ai(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _ai(monkeypatch, [])
    found = discovery.classify_url("https://acme.it/lavora-con-noi", _client(), session=db, profile=profile)
    assert found and found.kind == "jsonld" and found.config == {"url": "https://acme.it/lavora-con-noi"}
    assert fake.calls == []


def test_robots_disallow_skipped(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _ai(monkeypatch, [{"is_job_listing": True, "reason": "x"}])
    assert discovery.classify_url("https://privato.it/carriere", _client(), session=db, profile=profile) is None
    assert fake.calls == []


def test_ai_used_only_for_unknown_pages(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _ai(monkeypatch, [{"is_job_listing": True, "company": "Agenzia Finta", "reason": "Elenco offerte"},
                             {"is_job_listing": False, "company": None, "reason": "Articolo"}])
    yes = discovery.classify_url("https://agenzia.it/offerte", _client(), session=db, profile=profile)
    no = discovery.classify_url("https://blog.it/come-trovare-lavoro", _client(), session=db, profile=profile)
    assert yes and yes.kind == "jsonld" and yes.name == "Agenzia Finta" and no is None
    assert len(fake.calls) == 2 and len(json.loads(fake.calls[0]["messages"][0]["content"])["testo"]) <= 6000


def test_no_duplicate_proposals(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    _ai(monkeypatch, [])
    results = [WebResult(url="https://jobs.lever.co/acmefinta"), WebResult(url="https://jobs.lever.co/acmefinta/x"),
               WebResult(url="https://acme.it/lavora-con-noi"),
               WebResult(url="https://it.linkedin.com/jobs/magazziniere-lavori"),
               WebResult(url="https://it.indeed.com/q-magazziniere-l-bergamo-offerte-lavoro.html")]

    class Web:
        last_error = None

        def search(self, query: str, max_results: int = 10) -> list[WebResult]:
            return results

    monkeypatch.setattr(websearch, "get_backend", lambda: Web())
    first = discovery.run_discovery(db, profile, client=_client())
    assert sorted(s.kind for s in first) == ["ats", "jsonld"] and all(s.status == "proposta" for s in first)
    assert discovery.run_discovery(db, profile, client=_client()) == []
    assert len(db.exec(select(Source).where(Source.profile_id == profile.id,
                                            Source.status == "proposta")).all()) == 2


def test_discover_api(client, superuser_token_headers) -> None:  # type: ignore[no-untyped-def]
    from searchjob.core import tasks
    from searchjob.core.config import settings

    api, h = settings.API_V1_STR, superuser_token_headers
    pid = client.post(f"{api}/profiles/", json={"name": "ApiScoperta"}, headers=h).json()["id"]
    task = client.post(f"{api}/profiles/{pid}/sources/discover", headers=h).json()
    assert task["kind"] == "discovery.run"
    tasks.run_pending(ignore_schedule=True)
    assert client.get(f"{api}/tasks/{task['id']}", headers=h).json()["status"] == "done"


def test_local_and_private_addresses_never_read(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _ai(monkeypatch, [{"is_job_listing": True, "reason": "x"}] * 4)
    served: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        served.append(str(request.url))
        return httpx.Response(200, text=ROUTES["https://acme.it/lavora-con-noi"][1])

    answers_everything = httpx.Client(transport=httpx.MockTransport(handler))
    for url in ("http://127.0.0.1:8000/api/v1/", "http://localhost/lavora", "http://192.168.1.10/offerte",
                "file:///etc/passwd", "http://[::1]/x"):
        assert discovery.classify_url(url, answers_everything, session=db, profile=profile) is None
    assert fake.calls == [] and not served
