import json
import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.jobs import discovery, esco
from searchjob.jobs.sources import jsonld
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












def test_discover_api(client, superuser_token_headers) -> None:  # type: ignore[no-untyped-def]
    from searchjob.core import tasks
    from searchjob.core.config import settings

    api, h = settings.API_V1_STR, superuser_token_headers
    pid = client.post(f"{api}/profiles/", json={"name": f"ApiScoperta {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    task = client.post(f"{api}/profiles/{pid}/sources/discover", headers=h).json()
    assert task["kind"] == "discovery.run"
    tasks.run_pending(ignore_schedule=True)
    assert client.get(f"{api}/tasks/{task['id']}", headers=h).json()["status"] == "done"

