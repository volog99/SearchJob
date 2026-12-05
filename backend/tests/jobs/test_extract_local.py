"""Estrattore con NuExtract (spec estrazione locale §4, §4b, §6): pagine lunghe, tetto per giro, lettura locale per sito.

Nessuna rete né modello vero: Ollama finto (`FakeNuExtractServer`) e provider cloud finto."""

import json
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.ai.providers.nuextract import NuExtractProvider
from searchjob.ai.providers.openai_compat import OpenAICompatProvider
from searchjob.ai.runner import AllModelsFailed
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
    profile = Profile(owner_id=owner.id, name=f"Locale {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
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
               fallback: str = "consigliato", down: bool = False) -> FakeNuExtractServer:
    """Estrattore assegnato a NuExtract su un Ollama finto sul PC (`down`: Ollama spento)."""
    pc = _conn(db, "pc", "ollama", kind="locale")
    db.add(RoleSetting(role="estrattore", mode="fisso", connection_id=pc.id, model=MODEL, fallback=fallback))
    db.commit()
    server = FakeNuExtractServer(replies)
    client = httpx.Client(transport=httpx.MockTransport(_down)) if down else server.client()
    env["fakes"]["pc"] = NuExtractProvider(OpenAICompatProvider("http://localhost:11434/v1", None, is_local=True,
                                                                name="ollama", client=client))
    return server


def _down(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("Ollama spento", request=request)


def _serving(monkeypatch: pytest.MonkeyPatch, pages: dict[str, str]) -> list[str]:
    """Client delle fonti del giro vero: serve solo `pages` e registra ogni richiesta."""
    from searchjob.jobs import search

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        page = pages.get(str(request.url))
        return httpx.Response(200, text=page) if page is not None else httpx.Response(404)

    monkeypatch.setattr(search, "sources_client", lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    return seen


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

def test_search_round_reads_the_oldest_first_and_notes_the_deferred(db: Session, env: dict[str, Any],
                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """Giro vero (`run_search`): tetto 1, prima la fonte mai letta; l'altra non si scarica, resta senza errore e con
    la data di prima, e il giro lo dice in una nota. Al giro dopo tocca a lei."""
    from searchjob.jobs import search

    update_settings(db, {"local_pages_per_run": 1})
    server = _nuextract(db, env, [{"postings": [_item("Saldatore")]}] * 4)
    other = URL.replace("offerte", "altre")
    seen = _serving(monkeypatch, {URL: SHORT, other: SHORT})
    profile = env["profile"]
    profile.preferences = {"roles_wanted": ["cuoco"]}  # il Saldatore non passa il filtro: niente valutazione AI
    old = Source(profile_id=profile.id, kind="jsonld", name="vecchia", config={"url": other, "non_strutturata": True},
                 last_run_at=datetime.now(UTC) - timedelta(days=2))
    db.add_all([profile, old])
    db.commit()  # la vecchia entra per prima: senza ordine sarebbe letta lei
    new = Source(profile_id=profile.id, kind="jsonld", name="nuova", config={"url": URL, "non_strutturata": True})
    db.add(new)
    db.commit()
    first = search.run_search(db, profile)
    assert len(server.bodies) == 1 and URL in seen and other not in seen  # la rinviata non si scarica
    db.refresh(old)
    db.refresh(new)
    assert old.status == "attiva" and old.last_error is None and old.last_run_at < new.last_run_at  # type: ignore[operator]
    assert first.errors == [] and len(first.notes) == 1 and "vecchia" in first.notes[0] and "1 pagin" in first.notes[0]
    second = search.run_search(db, profile)
    assert len(server.bodies) == 2 and other in seen
    db.refresh(old)
    db.refresh(new)
    assert old.last_run_at > new.last_run_at  # type: ignore[operator]
    assert second.errors == [] and "nuova" in second.notes[0]


def test_zero_cap_in_the_round_says_local_reading_is_off(db: Session, env: dict[str, Any],
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.jobs import search

    update_settings(db, {"local_pages_per_run": 0})
    server = _nuextract(db, env, [])
    seen = _serving(monkeypatch, {URL: SHORT})
    pid = env["profile"].id
    db.add_all([Source(profile_id=pid, kind="jsonld", name="agenzia", config={"url": URL, "non_strutturata": True}),
                Source(profile_id=pid, kind="recipe_page", name="rotta", status="da_aggiornare",
                       config={"url": URL, "ripiego_confermato": True})])
    db.commit()
    run = search.run_search(db, env["profile"])
    assert server.bodies == [] and seen == []  # né modello né download
    assert run.errors == [] and len(run.notes) == 1
    assert "spenta" in run.notes[0] and "agenzia" in run.notes[0] and "rotta" in run.notes[0]


def test_ollama_down_without_site_option_reads_once_with_the_normal_chain(db: Session, env: dict[str, Any]) -> None:
    """Senza Ollama le finestre non vanno al cloud: una sola chiamata come prima, e il tetto non scende."""
    update_settings(db, {"local_pages_per_run": 1})
    _nuextract(db, env, [], down=True)
    fake = _cloud(db, env, [json.dumps({"postings": [_item("Saldatore", "Lodi")]})])
    with limits.search_round(db) as rnd:
        jobs = extract_postings(db, env["profile"].id, LONG, URL)
        assert rnd.used == 0  # il modello locale non ha lavorato
    assert [j.title for j in jobs] == ["Saldatore"] and len(fake.calls) == 1
    payload = json.loads(fake.calls[0]["messages"][0]["content"])
    assert set(payload) == {"url", "testo"} and len(payload["testo"]) == MAX_TEXT


def test_a_page_read_locally_counts_once(db: Session, env: dict[str, Any]) -> None:
    update_settings(db, {"local_pages_per_run": 5})
    _nuextract(db, env, [{"postings": []}] * 3)
    with limits.search_round(db) as rnd:
        extract_postings(db, env["profile"].id, LONG, URL)  # due finestre, una pagina
        assert rnd.used == 1
    assert extract_postings(db, env["profile"].id, SHORT, URL) == []  # fuori da un giro (anteprima): nessun tetto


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
    config: dict[str, Any] = {"url": URL, **({recipe_page.AI_READING: local} if local is not None else {})}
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


@pytest.mark.parametrize("ollama", ["assente", "spento"])
def test_site_option_without_a_local_model_never_goes_to_the_cloud(db: Session, env: dict[str, Any],
                                                                   monkeypatch: pytest.MonkeyPatch,
                                                                   ollama: str) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", lambda url, client, robots=None, **kw: SHORT)
    if ollama == "spento":
        _nuextract(db, env, [], down=True)
    fake = _cloud(db, env, [json.dumps({"postings": [_item("Saldatore")]})])
    source = _recipe_source(db, env, True)
    with httpx.Client() as client:
        assert fetch_source(db, source, SearchQuery(), client) == []
    assert source.status == "errore" and fake.calls == []
    if ollama == "assente":  # senza la scelta iniziale: si dice dove scegliere
        assert "Impostazioni → AI" in (source.last_error or "")


def test_site_option_api_owner_only(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": "Lettura locale"}, headers=h).json()["id"]
    sid = client.post(f"{API}/profiles/{pid}/sources", json={"kind": "recipe_page", "config": {"url": URL}},
                      headers=h).json()["id"]
    other = _user_headers(client, db)
    assert client.patch(f"{API}/sources/{sid}", json={"ai_reading": True}, headers=other).status_code == 404
    assert db.get(Source, uuid.UUID(sid)).config.get(recipe_page.AI_READING) is None  # type: ignore[union-attr]
    r = client.patch(f"{API}/sources/{sid}", json={"ai_reading": True}, headers=h)
    assert r.status_code == 200 and r.json()["config"] == {"url": URL, recipe_page.AI_READING: True}
    assert r.json()["status"] == "attiva"  # l'interruttore della fonte non cambia
    r = client.patch(f"{API}/sources/{sid}", json={"ai_reading": False}, headers=h)
    assert r.json()["config"][recipe_page.AI_READING] is False
    jsonld_sid = client.post(f"{API}/profiles/{pid}/sources", json={"kind": "jsonld", "config": {"url": URL}},
                             headers=h).json()["id"]
    assert client.patch(f"{API}/sources/{jsonld_sid}", json={"ai_reading": True}, headers=h).status_code == 422
    assert client.patch(f"{API}/sources/{sid}", json={"status": "disattiva"}, headers=h).json()["status"] == "disattiva"


def test_site_option_on_a_paused_recipe_turns_it_back_on(client: TestClient, superuser_token_headers: dict[str, str],
                                                         db: Session) -> None:
    """La ricetta rotta mette la fonte in pausa: accendere la lettura locale la rimette attiva (solo quella pausa)."""
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": "Ricetta rotta"}, headers=h).json()["id"]
    ids = [client.post(f"{API}/profiles/{pid}/sources", json={"kind": "recipe_page", "config": {"url": URL}},
                       headers=h).json()["id"] for _ in range(2)]
    paused, broken = (db.get(Source, uuid.UUID(i)) for i in ids)
    paused.status, paused.last_error = "da_aggiornare", "Da aggiornare: il sito è cambiato"  # type: ignore[union-attr]
    broken.status, broken.last_error = "errore", "Rete giù"  # type: ignore[union-attr]
    db.add_all([paused, broken])
    db.commit()
    r = client.patch(f"{API}/sources/{ids[0]}", json={"ai_reading": True}, headers=h)
    assert r.json()["status"] == "attiva" and r.json()["last_error"] is None
    r = client.patch(f"{API}/sources/{ids[1]}", json={"ai_reading": True}, headers=h)
    assert r.json()["status"] == "errore"  # un altro stato non cambia


@pytest.mark.parametrize("local", [True, False])
def test_fallback_with_site_option_stays_on_the_pc(db: Session, env: dict[str, Any], local: bool) -> None:
    from searchjob.jobs import find_sources

    fake = _cloud(db, env, [json.dumps({"postings": [_item("Saldatore")]})])
    source = _recipe_source(db, env, local)
    source.status = "da_aggiornare"
    client = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, text=SHORT) if str(r.url) == URL else httpx.Response(404)))
    if local:
        with pytest.raises(AllModelsFailed):
            find_sources.fallback_fetch(db, source, SearchQuery(), client)
        assert fake.calls == []  # scelta per sito senza la scelta iniziale: il ripiego non va al cloud
    else:
        assert [j.title for j in find_sources.fallback_fetch(db, source, SearchQuery(), client)] == ["Saldatore"]


# --- «Leggi con l'AI invece della ricetta» con la scelta iniziale (spec Provider AI liberi §6) --------------------

def _chosen(db: Session, **setting: Any) -> None:
    """Scelta iniziale dell'Estrattore fatta (di serie: modello automatico)."""
    db.exec(delete(RoleSetting).where(RoleSetting.role == "estrattore"))  # type: ignore[call-overload]
    db.add(RoleSetting(role="estrattore", chosen_at=datetime.now(UTC), **setting))
    db.commit()


def test_site_option_after_the_choice_reads_with_the_cloud_masked(db: Session, env: dict[str, Any],
                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    name = env["profile"].name  # «Locale xxxx»: nome e cognome noti, si pseudonimizzano
    monkeypatch.setattr(recipe_page, "fetch_page",
                        lambda url, client, robots=None, **kw: SHORT.replace("Sede di Lodi", f"Sede di Lodi, {name}"))
    _chosen(db)
    fake = _cloud(db, env, [json.dumps({"postings": [_item("Saldatore", "Lodi")]})])
    source = _recipe_source(db, env, True)
    with httpx.Client() as client:
        jobs = fetch_source(db, source, SearchQuery(roles=["saldatore"]), client)
    assert [j.title for j in jobs] == ["Saldatore"] and len(fake.calls) == 1
    assert "Saldatore" in fake.sent_text() and name not in fake.sent_text()


def test_site_option_after_the_choice_falls_back_to_the_normal_chain(db: Session, env: dict[str, Any],
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """Scelta fatta, Ollama spento: la pagina si legge una volta con la catena normale (ripiego anche per sito)."""
    monkeypatch.setattr(recipe_page, "fetch_page", lambda url, client, robots=None, **kw: SHORT)
    _nuextract(db, env, [], down=True)
    db.get(RoleSetting, "estrattore").chosen_at = datetime.now(UTC)  # type: ignore[union-attr]
    db.commit()
    fake = _cloud(db, env, [json.dumps({"postings": [_item("Saldatore")]})])
    source = _recipe_source(db, env, True)
    with httpx.Client() as client:
        assert [j.title for j in fetch_source(db, source, SearchQuery(), client)] == ["Saldatore"]
    assert len(fake.calls) == 1


def test_site_option_without_the_choice_stays_on_the_pc_in_a_mixed_chain(db: Session, env: dict[str, Any],
                                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(recipe_page, "fetch_page", lambda url, client, robots=None, **kw: SHORT)
    _cloud(db, env, [json.dumps({"postings": [_item("Cuoco")]})])
    server = _nuextract(db, env, [{"postings": [_item("Saldatore", "Lodi")]}])
    db.exec(delete(RoleSetting).where(RoleSetting.role == "estrattore"))  # type: ignore[call-overload]
    db.commit()  # modello automatico: il cloud può venire prima del PC nella catena
    source = _recipe_source(db, env, True)
    with httpx.Client() as client:
        jobs = fetch_source(db, source, SearchQuery(), client)
    assert env["fakes"]["cloud"].calls == []
    assert [j.title for j in jobs] == ["Saldatore"] and len(server.bodies) == 1


@pytest.mark.parametrize("config", [{}, {recipe_page.AI_READING: False}])
def test_pages_without_the_site_option_use_the_cloud_without_the_choice(db: Session, env: dict[str, Any],
                                                                        config: dict[str, Any]) -> None:
    """Non regressione: fonti senza scelta per sito (anche con la chiave assente) leggono col cloud come prima."""
    from searchjob.jobs import find_sources

    fake = _cloud(db, env, [json.dumps({"postings": [_item("Saldatore")]})] * 2)
    assert [j.title for j in extract_postings(db, env["profile"].id, SHORT, URL)] == ["Saldatore"]
    source = Source(profile_id=env["profile"].id, kind="recipe_page", name="Ditta", status="da_aggiornare",
                    config={"url": URL, **config})
    db.add(source)
    db.commit()
    client = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, text=SHORT) if str(r.url) == URL else httpx.Response(404)))
    assert [j.title for j in find_sources.fallback_fetch(db, source, SearchQuery(), client)] == ["Saldatore"]
    assert len(fake.calls) == 2


def test_fallback_with_site_option_after_the_choice_may_use_the_cloud(db: Session, env: dict[str, Any]) -> None:
    from searchjob.jobs import find_sources

    _chosen(db)
    fake = _cloud(db, env, [json.dumps({"postings": [_item("Saldatore")]})])
    source = _recipe_source(db, env, True)
    source.status = "da_aggiornare"
    client = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, text=SHORT) if str(r.url) == URL else httpx.Response(404)))
    assert [j.title for j in find_sources.fallback_fetch(db, source, SearchQuery(), client)] == ["Saldatore"]
    assert len(fake.calls) == 1
