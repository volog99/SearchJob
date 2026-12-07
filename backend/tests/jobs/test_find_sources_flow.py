import json
import uuid
from pathlib import Path

import httpx
import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.jobs import find_sources, search, websearch
from searchjob.jobs.find_sources import activate, find_sites
from searchjob.jobs.models import Source, SourceRecipe
from searchjob.jobs.sources import jsonld, register_adapter
from searchjob.jobs.websearch import WebResult
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings
from searchjob.settings.service import update_settings
from tests.fakes.fake_provider import FakeProvider

FIX = Path(__file__).parents[1] / "fixtures" / "sources"
LAYOUT = (FIX / "recipe_p1.html").read_text(encoding="utf-8")
JSONLD = (FIX / "jsonld.html").read_text(encoding="utf-8")


class _Web:
    def __init__(self, results: list[WebResult]) -> None:
        self.results = results

    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
        return self.results


def _sites(n: int) -> dict[str, str]:
    """n siti: i primi parlano di magazzino a Bergamo, gli altri d'altro."""
    pages = {}
    for i in range(n):
        body = "Magazziniere a Bergamo, turni" if i < 5 else ("Cuoco a Roma" if i < 10 else "Notizie varie")
        pages[f"https://sito{i}.it/lavora"] = f"<html><body><h1>Lavora con noi</h1><p>{body}</p></body></html>"
    return pages


@pytest.fixture
def profile(db: Session, monkeypatch: pytest.MonkeyPatch) -> Profile:
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Trova {uuid.uuid4().hex[:12]}",
                preferences={"roles_wanted": ["Magazziniere"], "zone": "Bergamo"})
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


@pytest.fixture
def fake_ai(monkeypatch: pytest.MonkeyPatch) -> FakeProvider:
    fake = FakeProvider([])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def _serve(monkeypatch: pytest.MonkeyPatch, pages: dict[str, str]) -> None:
    monkeypatch.setattr(websearch, "get_backend", lambda: _Web([WebResult(url=u, title="Lavora con noi")
                                                                for u in pages]))

    def fetch(url: str) -> str:
        if "robots" in url:
            raise PermissionError("robots")
        return pages.get(url, "")

    monkeypatch.setattr(find_sources, "_fetch", lambda session: fetch)


def test_at_most_20_sorted_by_pertinence(db: Session, profile: Profile, fake_ai: FakeProvider,
                                         monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, _sites(25))
    result = find_sites(db, profile)
    assert len(result.sites) == 20
    scores = [s.pertinence or 0 for s in result.sites]
    assert scores == sorted(scores, reverse=True)
    assert {s.domain for s in result.sites[:5]} == {f"sito{i}.it" for i in range(5)}
    assert result.review_cost_estimate > 0
    assert fake_ai.calls == []
    proposals = db.exec(select(Source).where(Source.profile_id == profile.id, Source.status == "proposta")).all()
    assert len(proposals) == 20


def test_blocked_portal_and_layout_kinds(db: Session, profile: Profile, fake_ai: FakeProvider,
                                         monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, {"https://it.indeed.com/offerte": "", "https://dittafinta.it/lavora": LAYOUT,
                         "https://acme.it/lavora": JSONLD, "https://www.linkedin.com/jobs": ""})
    update_settings(db, {"blocked_list": True})  # la lista dei portali parte spenta: qui la accende l'utente
    try:
        sites = {s.domain: s for s in find_sites(db, profile).sites}
    finally:
        update_settings(db, {"blocked_list": False})
    assert "linkedin.com" not in sites  # vietato: non si propone
    assert sites["indeed.com"].kind == "solo_email" and sites["indeed.com"].cost == 0
    assert sites["dittafinta.it"].kind == "layout" and sites["dittafinta.it"].cost > 0
    assert sites["acme.it"].kind == "jsonld_ats" and sites["acme.it"].cost == 0


def test_empty_profile_generic_and_na(db: Session, fake_ai: FakeProvider, monkeypatch: pytest.MonkeyPatch) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    empty = Profile(owner_id=owner.id, name=f"Vuoto {uuid.uuid4().hex[:12]}")
    db.add(empty)
    db.commit()
    _serve(monkeypatch, _sites(3))
    result = find_sites(db, empty)
    assert result.sites and all(s.pertinence is None for s in result.sites)


def test_activate_without_confirmation_spends_nothing(db: Session, profile: Profile, fake_ai: FakeProvider,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, {"https://dittafinta.it/lavora": LAYOUT, "https://acme.it/lavora": JSONLD,
                         "https://it.indeed.com/offerte": ""})
    find_sites(db, profile)
    out = {r.domain: r for r in activate(db, profile, [("dittafinta.it", "layout"), ("acme.it", "jsonld_ats"),
                                                       ("indeed.com", "solo_email")], confirmed=False)}
    assert out["dittafinta.it"].status == "conferma_costo" and out["dittafinta.it"].estimate
    assert out["acme.it"].status == "attiva"
    assert out["indeed.com"].status == "solo_email" and "indeed.com/jobs?q=Magazziniere" in (out["indeed.com"].guide or "")
    assert fake_ai.calls == []


def test_activate_layout_with_confirmation_learns(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    recipe = {"start_url": "https://dittafinta.it/lavora", "list_item": "div.job-card",
              "fields": {"title": {"css": "h2 a", "attr": "text"}, "url": {"css": "h2 a", "attr": "href"}}}
    fake = FakeProvider([json.dumps({"is_job_listing": True, "reason": "ok", "recipe": recipe})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    _serve(monkeypatch, {"https://dittafinta.it/lavora": LAYOUT})
    find_sites(db, profile)
    [res] = activate(db, profile, [("dittafinta.it", "layout")], confirmed=True)
    assert res.status == "proposta" and res.preview and res.source_id
    source = db.get(Source, res.source_id)
    assert source is not None and source.kind == "recipe_page"
    assert db.exec(select(SourceRecipe).where(SourceRecipe.source_id == source.id)).one()


def test_api_key_waits(db: Session, profile: Profile, fake_ai: FakeProvider, monkeypatch: pytest.MonkeyPatch) -> None:
    _serve(monkeypatch, {"https://portalefinto.it/offerte": (FIX / "developers.html").read_text(encoding="utf-8")})
    find_sites(db, profile)
    [res] = activate(db, profile, [("portalefinto.it", "api_ufficiale")], confirmed=False)
    assert res.status == "in_attesa_chiave" and res.guide


def test_outdated_source_skipped_and_fallback_needs_confirmation(db: Session, profile: Profile,
                                                                 fake_ai: FakeProvider,
                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    class _Adapter:
        kind = "recipe_page"

        def fetch(self, source: Source, query: object, *, client: httpx.Client) -> list:
            calls.append(source.name)
            return []

    from searchjob.jobs.sources import get_adapter

    original = get_adapter("recipe_page")
    register_adapter(_Adapter())  # type: ignore[arg-type]
    try:
        db.add(Source(profile_id=profile.id, kind="recipe_page", name="vecchia", status="da_aggiornare",
                      config={"url": "https://dittafinta.it/lavora"}))
        db.commit()
        monkeypatch.setattr(find_sources, "fallback_fetch", lambda *a, **k: pytest.fail("ripiego AI senza conferma"))
        search.run_search(db, profile)
    finally:
        register_adapter(original)
    assert calls == [] and fake_ai.calls == []


def test_api_find_activate_and_reviews(client, superuser_token_headers: dict[str, str], db: Session,  # noqa: ANN001
                                       fake_ai: FakeProvider, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.core.config import settings
    from searchjob.jobs import reputation as rep_mod
    from searchjob.jobs.reviews import Review

    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Api {uuid.uuid4().hex[:12]}",
                preferences={"roles_wanted": ["Magazziniere"], "zone": "Bergamo"})
    db.add(p)
    db.commit()
    _serve(monkeypatch, {"https://acme.it/lavora": JSONLD})
    api = f"{settings.API_V1_STR}/profiles/{p.id}/sources"
    r = client.post(f"{api}/find", headers=superuser_token_headers)
    assert r.status_code == 200 and r.json()["sites"][0]["domain"] == "acme.it"
    reviews = [Review(domain="acme.it", origin_site="forum.it", url=f"https://forum.it/{i}", excerpt=f"testo {i}")
               for i in range(6)]
    monkeypatch.setattr(rep_mod, "_default_collect", lambda session: lambda d: reviews)
    r = client.post(f"{api}/reviews", headers=superuser_token_headers, json={"domains": ["acme.it"]})
    assert r.status_code == 409 and fake_ai.calls == []
    r = client.post(f"{api}/activate", headers=superuser_token_headers,
                    json={"items": [{"domain": "acme.it", "kind": "jsonld_ats"}]})
    assert r.status_code == 200 and r.json()[0]["status"] == "attiva"
    source_id = r.json()[0]["source_id"]
    r = client.post(f"{settings.API_V1_STR}/sources/{source_id}/fallback", headers=superuser_token_headers,
                    json={"confirmed": True})
    assert r.status_code == 200 and r.json()["config"]["ripiego_confermato"] is True
