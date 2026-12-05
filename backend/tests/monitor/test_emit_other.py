"""Gli ultimi punti di emissione (piano del monitor, M4): scoperta di fonti e aziende, link morti, import a mano,
ripiego AI, affinità, verifica del collegamento. Per ognuno successo, fallimento e caso vuoto; risultati invariati."""

import uuid
from collections.abc import Generator
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob import monitor
from searchjob.affinity import model
from searchjob.affinity.service import refresh
from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.ai.providers.base import ProviderError
from searchjob.applications import quick_apply
from searchjob.companies import find as companies
from searchjob.core.config import settings
from searchjob.jobs import find_sources, manual, search, websearch
from searchjob.jobs.models import Job, Source
from searchjob.jobs.sources import SearchQuery, extract_ai, register_adapter
from searchjob.jobs.sources.base import RawJob, SourceDeferred
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_encoder import fake_encode

API = settings.API_V1_STR


@pytest.fixture(autouse=True)
def _clean() -> Generator[None]:
    monitor.clear()
    yield
    monitor.clear()


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Emissioni {uuid.uuid4().hex[:12]}")  # scheda e preferenze vuote
    db.add(p)
    db.commit()
    return p


def _ends(kind: str) -> list[Any]:
    return [e.event for e in monitor.since(None)[1] if e.event.type == kind and e.phase != "inizio"]


class _Web:
    def __init__(self, error: str | None = None) -> None:
        self.last_error = error

    def search(self, query: str, max_results: int = 10) -> list[Any]:
        return []


def test_find_sites_empty_and_unavailable(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(websearch, "get_backend", lambda: _Web())
    assert find_sources.find_sites(db, profile).sites == []
    end = _ends("scoperta")[-1]
    assert (end.operation, end.found, end.outcome, end.failure) == ("siti", 0, "ok", None)
    monkeypatch.setattr(websearch, "get_backend", lambda: _Web("Servizio spento"))
    monkeypatch.setattr("searchjob.jobs.discovery.discovery_queries", lambda *a: ["lavoro"])
    with pytest.raises(find_sources.SearchUnavailable):
        find_sources.find_sites(db, profile)
    end = _ends("scoperta")[-1]
    assert end.outcome == "errore" and end.failure.error_class == "SearchUnavailable"


def test_add_by_hand_shows_only_the_host(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(find_sources, "_classify", lambda *a: None)
    url = "https://www.ditta-finta.it/lavora-con-noi/mario?email=mario@posta.it"
    with pytest.raises(ValueError, match="non risponde"):
        find_sources.add_by_hand(db, profile, url)
    end = _ends("scoperta")[-1]
    assert (end.operation, end.name, end.outcome) == ("a_mano", "ditta-finta.it", "errore")
    assert "mario" not in str(monitor.since(None)[1])
    classified = find_sources.classify_site(url, "", None, find_sources.limits(db))
    monkeypatch.setattr(find_sources, "_classify", lambda *a: (classified, ""))
    monkeypatch.setattr(find_sources, "_site", lambda *a: SimpleNamespace(
        domain="ditta-finta.it", name="x", url=url, kind="layout", reason="", pertinence=None, cost=0, guide=None))
    source = find_sources.add_by_hand(db, profile, url)
    assert source.status == "proposta"
    end = _ends("scoperta")[-1]
    assert (end.found, end.outcome) == (1, "ok")
    monkeypatch.setattr(find_sources, "_classify", lambda *a: None)
    with pytest.raises(ValueError):
        find_sources.add_by_hand(db, profile, "")  # indirizzo vuoto: nessun nome
    assert _ends("scoperta")[-1].name in (None, "")


@pytest.mark.parametrize(("status", "found", "outcome"), [
    ("proposta", 1, "ok"), ("conferma_costo", 0, "ok"), ("non_leggibile", 0, "errore")])
def test_relearn_and_activate(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch, status: str,
                              found: int, outcome: str) -> None:
    source = Source(profile_id=profile.id, kind="sito", name="Ditta Finta", status="proposta",
                    config={"domain": "ditta-finta.it", "url": "https://ditta-finta.it/lavoro"})
    db.add(source)
    db.commit()
    done = find_sources.Activation("ditta-finta.it", status, source.id)
    monkeypatch.setattr(find_sources, "_activate_one", lambda *a: done)
    assert find_sources.activate(db, profile, [("ditta-finta.it", "layout")], confirmed=False) == [done]
    end = _ends("scoperta")[-1]
    assert (end.operation, end.name, end.found, end.outcome) == ("attiva", "ditta-finta.it", found, outcome)
    assert find_sources.relearn(db, profile, source, confirmed=False) == done
    end = _ends("scoperta")[-1]
    assert (end.operation, end.name, end.found, end.outcome) == ("reimpara", "Ditta Finta", found, outcome)


def test_activate_nothing(db: Session, profile: Profile) -> None:
    assert find_sources.activate(db, profile, [], confirmed=False) == []
    end = _ends("scoperta")[-1]
    assert (end.name, end.found, end.outcome) == (None, 0, "ok")


def test_companies_ok_partial_and_error_without_names(db: Session, profile: Profile,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(companies.web_finder, "find", lambda *a: [])
    monkeypatch.setattr(companies.places, "api_key", lambda: None)
    monkeypatch.setattr(companies, "find_comune", lambda town: {"lat": 45.7, "lon": 9.6})
    monkeypatch.setattr(companies.osm, "find", lambda *a: [])
    result = companies.find_companies(db, profile, sector="logistica", comune="Comunespia", client=httpx.Client())
    assert result.candidates == [] and result.warnings == []
    end = _ends("aziende")[-1]
    assert (end.found, end.outcome) == (0, "ok")
    monkeypatch.setattr(companies, "find_comune", lambda town: None)
    result = companies.find_companies(db, profile, sector="logistica", comune="Comunespia", client=httpx.Client())
    assert result.warnings and _ends("aziende")[-1].outcome == "parziale"
    with pytest.raises(companies.MissingInput):
        companies.find_companies(db, profile)  # profilo vuoto
    assert _ends("aziende")[-1].outcome == "errore"
    assert "comunespia" not in str(monitor.since(None)[1]).lower()


class _Adapter:
    kind = "finta_link"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        from datetime import UTC, datetime

        return [RawJob(source_kind=self.kind, external_id=f"l:{n}", title=f"Magazziniere {n}", company=f"Ditta {n}",
                       url=f"https://ditta-finta.it/annuncio/{n}", fetched_at=datetime.now(UTC)) for n in range(3)]


def test_links_of_a_search_round_make_one_event(db: Session, profile: Profile,
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    register_adapter(_Adapter())
    db.add(Source(profile_id=profile.id, kind="finta_link", status="attiva"))
    db.commit()
    monkeypatch.setattr(search, "LINK_CHECK_KINDS", {"finta_link"})
    monkeypatch.setattr(search, "link_dead", lambda url, client=None: url.endswith("/1"))
    run = search.run_search(db, profile)
    assert run.new == 3
    (event,) = _ends("link")
    assert (event.checked, event.dead) == (3, 1)
    monitor.clear()
    search.run_search(db, profile)  # niente di nuovo: nessun link controllato, nessun evento
    assert _ends("link") == []


def test_search_without_ai_shows_one_error_row_and_stays_done(db: Session, profile: Profile,
                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    """Prova reale del 05/12/2026: «Valutazione AI non riuscita: Nessun provider AI collegato» era invisibile."""
    register_adapter(_Adapter())
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.add(Source(profile_id=profile.id, kind="finta_link", status="attiva"))
    db.commit()
    monkeypatch.setattr(search, "link_dead", lambda url, client=None: False)
    with monitor.activity(monitor.ActivityEvent(kind="lavoro", name="search.run")) as act:
        run = search.run_search(db, profile)
    assert run.new == 3 and any("Valutazione AI non riuscita" in e for e in run.errors)
    rows = [e for e in monitor.since(None)[1] if e.event.type == "ai_non_usata"]
    assert [(e.activity_id, e.event.reason) for e in rows] == [(act.id, "nessun_modello")]  # type: ignore[union-attr]
    (end,) = [e.event for e in monitor.since(None)[1] if e.event.type == "attivita" and e.phase == "fine"]
    assert end.status == "fatto"  # type: ignore[union-attr]  # l'esito del lavoro non cambia


@pytest.mark.parametrize("dead", [True, False])
def test_quick_apply_link(monkeypatch: pytest.MonkeyPatch, dead: bool) -> None:
    monkeypatch.setattr(search, "link_dead", lambda url, client=None: dead)
    assert quick_apply.link_alive("https://ditta-finta.it/a") is not dead
    (event,) = _ends("link")
    assert (event.checked, event.dead) == (1, int(dead))


def test_quick_apply_forbidden_portal_is_not_checked() -> None:
    assert quick_apply.link_alive("https://www.linkedin.com/jobs/view/1") is True
    assert _ends("link") == []


@pytest.mark.parametrize(("payload", "origin"), [
    ({"url": "https://ditta-finta.it/mario"}, "link"), ({"text": "Cercasi magazziniere spia"}, "testo"),
    ({}, "link")])
def test_import_ok_and_error(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch,
                             payload: dict[str, Any], origin: str) -> None:
    done = (SimpleNamespace(id=uuid.uuid4()), SimpleNamespace(score=70))
    monkeypatch.setattr(manual, "import_manual", lambda *a: done)
    full = {"profile_id": str(profile.id), **payload}
    assert manual.run_import_task(full)["score"] == 70
    end = _ends("import")[-1]
    assert (end.origin, end.outcome) == (origin, "ok")

    def fail(*_a: Any) -> None:
        raise ValueError("testo-spia")

    monkeypatch.setattr(manual, "import_manual", fail)
    with pytest.raises(ValueError):
        manual.run_import_task(full)
    end = _ends("import")[-1]
    assert end.outcome == "errore" and "spia" not in str(monitor.since(None)[1])


def test_import_of_a_deleted_profile_makes_no_event(db: Session) -> None:
    assert manual.run_import_task({"profile_id": str(uuid.uuid4())}) == {"skipped": True}
    assert _ends("import") == []


@pytest.mark.parametrize(("exc", "outcome"), [(None, "ok"), (SourceDeferred(), "rimandata"),
                                              (httpx.ConnectError("x"), "errore")])
def test_fallback_fetch(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch, exc: Exception | None,
                        outcome: str) -> None:
    source = Source(profile_id=profile.id, kind="sito", name="", status="da_aggiornare",
                    config={"url": "https://ditta-finta.it/lavoro"})
    db.add(source)
    db.commit()

    def turn(*_a: Any, **_k: Any) -> None:
        if isinstance(exc, SourceDeferred):
            raise exc

    def page(*_a: Any, **_k: Any) -> str:
        if exc is not None:
            raise exc
        return "<html></html>"

    monkeypatch.setattr(extract_ai, "local_turn", turn)
    monkeypatch.setattr(manual, "fetch_page", page)
    monkeypatch.setattr(extract_ai, "source_postings", lambda *a, **k: [])
    if exc is None:
        assert find_sources.fallback_fetch(db, source, SearchQuery(), httpx.Client()) == []
    else:
        with pytest.raises(type(exc)):
            find_sources.fallback_fetch(db, source, SearchQuery(), httpx.Client())
    end = _ends("ripiego")[-1]
    assert (end.name, end.outcome, end.jobs) == ("", outcome, 0 if exc is None else None)
    assert (end.failure is not None) is (outcome == "errore")


def test_affinity_only_when_something_was_recomputed(db: Session, profile: Profile) -> None:
    model.set_encoder(None)
    assert refresh(db, profile) == 0 and _ends("affinita") == []
    model.set_encoder(fake_encode)
    try:
        assert refresh(db, profile) == 0 and _ends("affinita") == []
        db.add(Job(profile_id=profile.id, data={"title": "Magazziniere"}))
        db.commit()
        assert refresh(db, profile) == 1
        (event,) = _ends("affinita")
        assert event.jobs == 1 and event.seconds is not None
        assert refresh(db, profile) == 0 and len(_ends("affinita")) == 1
    finally:
        model.set_encoder(None)


@pytest.mark.parametrize("fails", [False, True])
def test_verify_connection(db: Session, client: TestClient, superuser_token_headers: dict[str, str],
                           monkeypatch: pytest.MonkeyPatch, fails: bool) -> None:
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    conn = ProviderConnection(kind="api", provider="anthropic", label="etichetta-spia")
    db.add(conn)
    db.commit()

    def factory(_conn: Any) -> Any:
        if fails:
            raise ProviderError("auth", "chiave-spia")
        return SimpleNamespace(list_models=lambda: [])

    monkeypatch.setattr(runner, "provider_factory", factory)
    response = client.post(f"{API}/ai/connections/{conn.id}/verify", headers=superuser_token_headers)
    assert response.status_code == 200 and response.json()["ok"] is not fails
    end = _ends("verifica")[-1]
    assert (end.provider, end.outcome) == ("anthropic", "errore" if fails else "ok")
    assert (end.failure.category if end.failure else None) == ("chiave" if fails else None)
    assert "spia" not in str(monitor.since(None)[1])
    db.delete(conn)
    db.commit()
