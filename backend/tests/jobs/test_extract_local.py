"""Estrattore con NuExtract (spec estrazione locale §4, §4b, §6): pagine lunghe, tetto per giro, lettura locale per sito.

Nessuna rete né modello vero: Ollama finto (`FakeNuExtractServer`) e provider cloud finto."""

import json
import uuid
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.ai.providers.nuextract import NuExtractProvider
from searchjob.ai.providers.openai_compat import OpenAICompatProvider
from searchjob.core.config import settings
from searchjob.jobs import limits
from searchjob.jobs.models import Source
from searchjob.jobs.sources import (
    SearchQuery,
    fetch_source,
    jsonld,
    recipe_page,
    windows,
)
from searchjob.jobs.sources.base import SourceDeferred
from searchjob.jobs.sources.extract_ai import MAX_POSTINGS, MAX_TEXT, extract_postings
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings
from tests.api.routes.test_profiles import _user_headers
from tests.fakes.fake_nuextract import FakeNuExtractServer
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
MODEL = "nuextract3-searchjob:latest"
URL = "https://agenzia-finta.it/offerte"
SHORT = "<html><body><h2>Saldatore</h2><p>Sede di Lodi</p><h2>Cuoco</h2><p>Monza</p></body></html>"
# ~40.000 caratteri di testo: due finestre; il Carrellista sta nel tratto che le due finestre hanno in comune
LONG = ("<html><body><p>Saldatore a Lodi</p><p>" + "parola " * 3780 + "</p><p>Carrellista a Pavia</p><p>"
        + "parola " * 1900 + "</p><p>Cuoco a Monza</p></body></html>")


def _item(title: str, location: str | None = None, description: str | None = None) -> dict[str, Any]:
    return {"title": title, "company": None, "location": location, "description": description, "url": None,
            "apply_email": None}


@pytest.fixture()
def env(db: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[dict[str, Any]]:
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"Locale {uuid.uuid4().hex[:8]}")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    fakes: dict[str, Any] = {}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fakes[conn.label])
    yield {"profile": profile, "fakes": fakes}
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    update_settings(db, {"local_pages_per_run": None})


def _conn(db: Session, label: str, provider: str, kind: str = "api") -> ProviderConnection:
    conn = ProviderConnection(kind=kind, provider=provider, label=label)
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return conn


def _nuextract(db: Session, env: dict[str, Any], replies: list[dict | str],
               fallback: str = "consigliato") -> FakeNuExtractServer:
    """Estrattore assegnato a NuExtract su un Ollama finto sul PC."""
    pc = _conn(db, "pc", "ollama", kind="locale")
    db.add(RoleSetting(role="estrattore", mode="fisso", connection_id=pc.id, model=MODEL, fallback=fallback))
    db.commit()
    server = FakeNuExtractServer(replies)
    env["fakes"]["pc"] = NuExtractProvider(OpenAICompatProvider("http://localhost:11434/v1", None, is_local=True,
                                                                name="ollama", client=server.client()))
    return server


def _cloud(db: Session, env: dict[str, Any], replies: list[str]) -> FakeProvider:
    _conn(db, "cloud", "anthropic")
    env["fakes"]["cloud"] = FakeProvider(replies)
    return env["fakes"]["cloud"]


def _roles(body: dict[str, Any]) -> list[str]:
    return [m["role"] for m in body["messages"]]


# --- pagine lunghe -------------------------------------------------------------------------------------------

def test_long_page_is_split_and_a_posting_across_two_windows_is_not_doubled(db: Session, env: dict[str, Any]) -> None:
    server = _nuextract(db, env, [
        {"postings": [_item("Saldatore", "Lodi"), _item("Carrellista", "Pavia")]},
        {"postings": [_item("Saldatore", "Lodi"), _item("Carrellista", "Pavia", "Muletto e magazzino"),
                      _item("Cuoco", "Monza")]}])
    jobs = extract_postings(db, env["profile"].id, LONG, URL)
    assert [j.title for j in jobs] == ["Saldatore", "Carrellista", "Cuoco"]
    assert jobs[1].description == "Muletto e magazzino"  # i campi vuoti si completano con la finestra dopo
    assert len(server.bodies) == 2
    first, second = server.bodies
    assert "previous_output" not in _roles(first)
    assert _roles(second) == ["template", "instructions", "previous_output", "user"]
    previous = json.loads(second["messages"][2]["content"])
    assert [p["title"] for p in previous["postings"]] == ["Saldatore", "Carrellista"]
    assert all(len(b["messages"][-1]["content"]) <= windows.WINDOW_CHARS for b in server.bodies)
    assert "Carrellista" in first["messages"][-1]["content"] and "Carrellista" in second["messages"][-1]["content"]
    assert "Cuoco" in second["messages"][-1]["content"] and "Cuoco" not in first["messages"][-1]["content"]


def test_previous_output_has_only_verified_postings_with_short_descriptions(db: Session, env: dict[str, Any]) -> None:
    server = _nuextract(db, env, [
        {"postings": [_item("Saldatore", "Lodi", "x" * 1000), _item("Astronauta")]}, {"postings": []}])
    extract_postings(db, env["profile"].id, LONG, URL)
    previous = json.loads(server.bodies[1]["messages"][2]["content"])["postings"]
    assert [p["title"] for p in previous] == ["Saldatore"]  # l'inventato non torna al modello
    assert len(previous[0]["description"]) == 300


def test_postings_are_capped_after_merging_the_windows(db: Session, env: dict[str, Any]) -> None:
    titles = [f"Operaio {i}" for i in range(30)]
    page = "<html><body>" + "".join(f"<p>{t} a Lodi</p>" for t in titles) + "<p>" + "parola " * 5000 + "</p></body></html>"
    _nuextract(db, env, [{"postings": [_item(t, f"Lodi {t}") for t in titles[:15]]},
                         {"postings": [_item(t, f"Lodi {t}") for t in titles[15:]]}])
    jobs = extract_postings(db, env["profile"].id, page, URL)
    assert len(jobs) == MAX_POSTINGS == 20


def test_failed_later_window_keeps_what_was_read(db: Session, env: dict[str, Any]) -> None:
    server = _nuextract(db, env, [{"postings": [_item("Saldatore", "Lodi")]}, "non è JSON"], fallback="fermati")
    jobs = extract_postings(db, env["profile"].id, LONG, URL)
    assert [j.title for j in jobs] == ["Saldatore"] and len(server.bodies) == 2


def test_other_models_read_the_page_as_before(db: Session, env: dict[str, Any]) -> None:
    """Modello non NuExtract: niente spezzatura né `previous_output`, testo tagliato a `MAX_TEXT` come prima."""
    fake = _cloud(db, env, [json.dumps({"postings": [_item("Saldatore", "Lodi")]})])
    jobs = extract_postings(db, env["profile"].id, LONG, URL)
    assert [j.title for j in jobs] == ["Saldatore"]
    assert len(fake.calls) == 1
    payload = json.loads(fake.calls[0]["messages"][0]["content"])
    assert set(payload) == {"url", "testo"} and len(payload["testo"]) == MAX_TEXT


def test_empty_page_and_empty_fields(db: Session, env: dict[str, Any]) -> None:
    server = _nuextract(db, env, [{"postings": [{"title": "Saldatore", "company": None, "location": None,
                                                 "description": None, "url": None, "apply_email": None}]},
                                  {"postings": None}])
    jobs = extract_postings(db, env["profile"].id, SHORT, URL)
    assert [j.title for j in jobs] == ["Saldatore"] and jobs[0].location is None
    assert extract_postings(db, env["profile"].id, "", URL) == []
    assert len(server.bodies) == 2


# --- tetto per giro ------------------------------------------------------------------------------------------

def test_round_cap_leaves_the_other_pages_for_the_next_round(db: Session, env: dict[str, Any]) -> None:
    update_settings(db, {"local_pages_per_run": 1})
    server = _nuextract(db, env, [{"postings": [_item("Saldatore")]}] * 3)
    first = Source(profile_id=env["profile"].id, kind="jsonld", config={"url": URL, "non_strutturata": True})
    second = Source(profile_id=env["profile"].id, kind="jsonld", config={"url": URL, "non_strutturata": True})
    db.add_all([first, second])
    db.commit()
    client = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, text=SHORT) if str(r.url) == URL else httpx.Response(404)))
    with limits.search_round(db):
        assert [j.title for j in fetch_source(db, first, SearchQuery(), client)] == ["Saldatore"]
        assert fetch_source(db, second, SearchQuery(), client) == []
    assert len(server.bodies) == 1
    assert first.last_run_at is not None
    assert second.status == "attiva" and second.last_error is None and second.last_run_at is None  # senza errore
    with limits.search_round(db):  # giro dopo: tocca alla seconda
        assert [j.title for j in fetch_source(db, second, SearchQuery(), client)] == ["Saldatore"]
    assert extract_postings(db, env["profile"].id, SHORT, URL)  # fuori da un giro (anteprima): nessun tetto


def test_cloud_pages_do_not_count_in_the_local_cap(db: Session, env: dict[str, Any]) -> None:
    update_settings(db, {"local_pages_per_run": 0})
    _cloud(db, env, [json.dumps({"postings": [_item("Saldatore")]})])
    with limits.search_round(db):
        assert [j.title for j in extract_postings(db, env["profile"].id, SHORT, URL)] == ["Saldatore"]


def test_zero_cap_defers_every_local_page(db: Session, env: dict[str, Any]) -> None:
    update_settings(db, {"local_pages_per_run": 0})
    server = _nuextract(db, env, [])
    with limits.search_round(db), pytest.raises(SourceDeferred):
        extract_postings(db, env["profile"].id, SHORT, URL)
    assert server.bodies == []


def test_cap_is_in_the_limits_api(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    path = f"{API}/settings/sources-limits"
    assert client.get(path, headers=superuser_token_headers).json()["local_pages_per_run"] == 10
    r = client.put(path, headers=superuser_token_headers, json={"local_pages_per_run": 3})
    assert r.status_code == 200 and r.json()["local_pages_per_run"] == 3
    db.expire_all()  # la riga delle impostazioni l'ha cambiata la richiesta, con un'altra sessione
    assert limits.limits(db).local_pages_per_run == 3
    assert client.put(path, headers=superuser_token_headers, json={"local_pages_per_run": -1}).status_code == 422
    assert client.put(path, headers=superuser_token_headers, json={}).json()["local_pages_per_run"] == 3
    update_settings(db, {"local_pages_per_run": None})


# --- «Leggi con il modello locale» sui siti con la ricetta -------------------------------------------------------

def _recipe_source(db: Session, env: dict[str, Any], local: bool | None) -> Source:
    config: dict[str, Any] = {"url": URL, **({recipe_page.LOCAL_READING: local} if local is not None else {})}
    source = Source(profile_id=env["profile"].id, kind="recipe_page", name="Ditta", config=config)
    db.add(source)
    db.commit()
    return source


def test_site_option_on_reads_with_the_local_model(db: Session, env: dict[str, Any],
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", lambda url, client, robots=None, **kw: SHORT)
    server = _nuextract(db, env, [{"postings": [_item("Saldatore", "Lodi"), _item("Cuoco")]}])
    source = _recipe_source(db, env, True)
    with httpx.Client() as client:
        jobs = fetch_source(db, source, SearchQuery(roles=["saldatore"]), client)
    assert [j.title for j in jobs] == ["Saldatore"] and jobs[0].source_kind == "recipe_page"
    assert len(server.bodies) == 1 and source.status != "errore"


@pytest.mark.parametrize("local", [None, False])
def test_site_option_off_keeps_the_recipe(db: Session, env: dict[str, Any], monkeypatch: pytest.MonkeyPatch,
                                          local: bool | None) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", lambda url, client, robots=None, **kw: SHORT)
    server = _nuextract(db, env, [])
    source = _recipe_source(db, env, local)
    with httpx.Client() as client:
        assert fetch_source(db, source, SearchQuery(), client) == []
    assert source.status == "errore" and "ricetta" in (source.last_error or "")  # strada della ricetta
    assert server.bodies == []


def test_site_option_without_a_local_model_never_goes_to_the_cloud(db: Session, env: dict[str, Any],
                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", lambda url, client, robots=None, **kw: SHORT)
    fake = _cloud(db, env, [json.dumps({"postings": [_item("Saldatore")]})])
    source = _recipe_source(db, env, True)
    with httpx.Client() as client:
        assert fetch_source(db, source, SearchQuery(), client) == []
    assert source.status == "errore" and "locale" in (source.last_error or "")
    assert fake.calls == []


def test_site_option_api_owner_only(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": "Lettura locale"}, headers=h).json()["id"]
    sid = client.post(f"{API}/profiles/{pid}/sources", json={"kind": "recipe_page", "config": {"url": URL}},
                      headers=h).json()["id"]
    other = _user_headers(client, db)
    assert client.patch(f"{API}/sources/{sid}", json={"local_reading": True}, headers=other).status_code == 404
    assert db.get(Source, uuid.UUID(sid)).config.get(recipe_page.LOCAL_READING) is None  # type: ignore[union-attr]
    r = client.patch(f"{API}/sources/{sid}", json={"local_reading": True}, headers=h)
    assert r.status_code == 200 and r.json()["config"] == {"url": URL, recipe_page.LOCAL_READING: True}
    assert r.json()["status"] == "attiva"  # l'interruttore della fonte non cambia
    r = client.patch(f"{API}/sources/{sid}", json={"local_reading": False}, headers=h)
    assert r.json()["config"][recipe_page.LOCAL_READING] is False
    jsonld_sid = client.post(f"{API}/profiles/{pid}/sources", json={"kind": "jsonld", "config": {"url": URL}},
                             headers=h).json()["id"]
    assert client.patch(f"{API}/sources/{jsonld_sid}", json={"local_reading": True}, headers=h).status_code == 422
    assert client.patch(f"{API}/sources/{sid}", json={"status": "disattiva"}, headers=h).json()["status"] == "disattiva"


def test_search_round_caps_local_pages_and_a_deferred_source_is_not_an_error(db: Session, env: dict[str, Any],
                                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.jobs import find_sources, search
    from searchjob.jobs.sources import get_adapter, register_adapter

    update_settings(db, {"local_pages_per_run": 1})
    read: list[str] = []

    class _LocalAdapter:
        kind = "recipe_page"

        def fetch(self, source: Source, query: object, *, client: httpx.Client) -> list:
            if not limits.take_local_page():
                raise SourceDeferred("al giro dopo")
            read.append(source.name)
            return []

    def _deferred(*a: object, **k: object) -> list:
        raise SourceDeferred("al giro dopo")

    monkeypatch.setattr(find_sources, "fallback_fetch", _deferred)
    original = get_adapter("recipe_page")
    register_adapter(_LocalAdapter())  # type: ignore[arg-type]
    try:
        pid = env["profile"].id
        sites = [Source(profile_id=pid, kind="recipe_page", name=n, config={"url": URL}) for n in ("uno", "due")]
        old = Source(profile_id=pid, kind="recipe_page", name="vecchia", status="da_aggiornare",
                     config={"url": URL, "ripiego_confermato": True})
        db.add_all([*sites, old])
        db.commit()
        run = search.run_search(db, env["profile"])
    finally:
        register_adapter(original)
    assert len(read) == 1  # tetto 1: la seconda pagina aspetta il giro dopo
    later = next(s for s in sites if s.name not in read)
    db.refresh(later)
    assert later.status == "attiva" and later.last_error is None and later.last_run_at is None
    assert run.errors == []  # né la fonte rinviata né il ripiego rinviato sono errori
