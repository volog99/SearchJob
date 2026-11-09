import json
import uuid
from pathlib import Path

import httpx
import respx
from sqlmodel import Session, select

from searchjob.core.vault import vault
from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, fetch_source, get_adapter, normalize
from searchjob.models import User
from searchjob.profiles.models import Profile

FIX = Path(__file__).parents[1] / "fixtures" / "ats"
QUERY = SearchQuery(roles=["magazziniere"], zone="Bergamo", radius_km=20)


def _source(kind: str, db: Session | None = None) -> Source:
    if db is None:
        return Source(profile_id=uuid.uuid4(), kind=kind)
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name="Api")
    db.add(profile)
    db.commit()
    return Source(profile_id=profile.id, kind=kind)


def _keys() -> None:
    vault.reset()
    vault.setup("password-test")
    vault.put_secret("api:adzuna", "id-finto:chiave-finta")
    vault.put_secret("api:jooble", "chiave-jooble")


@respx.mock
def test_adzuna_maps_fields_and_salary() -> None:
    _keys()
    route = respx.get("https://api.adzuna.com/v1/api/jobs/it/search/1").mock(
        return_value=httpx.Response(200, json=json.loads((FIX / "adzuna.json").read_text())))
    jobs = get_adapter("adzuna").fetch(_source("adzuna"), QUERY, client=httpx.Client())
    params = route.calls[0].request.url.params
    assert params["what"] == "magazziniere" and params["where"] == "Bergamo" and params["distance"] == "20"
    assert params["app_id"] == "id-finto" and params["app_key"] == "chiave-finta"
    first, second = jobs
    assert first.title == "Magazziniere turni" and first.company == "Logistica Finta Srl"
    assert first.external_id == "adzuna:4400001" and first.description == "Carico e scarico merci…"
    assert (first.salary_min, first.salary_max, first.salary_unit) == (22000, 26000, "ral")
    assert first.posted_at == "2026-11-01T08:00:00Z" and first.contract == "permanent, full_time"
    assert second.company is None and second.salary_min is None  # stipendio stimato: non si inventa


@respx.mock
def test_jooble_maps_fields() -> None:
    _keys()
    route = respx.post("https://jooble.org/api/chiave-jooble").mock(
        return_value=httpx.Response(200, json=json.loads((FIX / "jooble.json").read_text())))
    [raw] = get_adapter("jooble").fetch(_source("jooble"), QUERY, client=httpx.Client())
    assert json.loads(route.calls[0].request.content) == {
        "keywords": "magazziniere", "location": "Bergamo", "radius": "20", "page": "1"}
    assert raw.title == "Addetto picking" and raw.description == "Preparazione ordini con palmare"
    assert raw.external_id == "jooble:991234" and raw.url == "https://it.jooble.org/desc/991234"
    job = normalize(raw)
    assert (job.salary_min, job.salary_max, job.salary_unit) == (1400, 1600, "netto_mese")


@respx.mock(assert_all_called=False)
def test_missing_key_sets_source_to_configure_without_network(db: Session) -> None:
    vault.reset()
    vault.setup("password-test")
    for kind, name in (("adzuna", "Adzuna"), ("jooble", "Jooble")):
        source = _source(kind, db)
        assert fetch_source(db, source, QUERY, httpx.Client()) == []
        assert source.status == "da_configurare" and name in (source.last_error or "")
        assert "chiave" in (source.last_error or "").lower() and source.last_run_at is None
    assert respx.calls.call_count == 0  # nessuna chiamata di rete senza chiave


@respx.mock
def test_source_to_configure_becomes_active_once_key_is_saved(db: Session) -> None:
    _keys()
    respx.post("https://jooble.org/api/chiave-jooble").mock(return_value=httpx.Response(200, json={"jobs": []}))
    source = _source("jooble", db)
    source.status, source.last_error = "da_configurare", "Jooble: inserisci la chiave API"
    assert fetch_source(db, source, QUERY, httpx.Client()) == []
    assert source.status == "attiva" and source.last_error is None


@respx.mock
def test_timeout_sets_error_not_raise(db: Session) -> None:
    _keys()
    respx.get("https://api.adzuna.com/v1/api/jobs/it/search/1").mock(side_effect=httpx.ConnectTimeout("lento"))
    source = _source("adzuna", db)
    assert fetch_source(db, source, QUERY, httpx.Client()) == []
    assert source.status == "errore" and "Adzuna" in (source.last_error or "")
    assert "chiave-finta" not in (source.last_error or "")


@respx.mock
def test_empty_query_searches_broadly() -> None:
    _keys()
    route = respx.get("https://api.adzuna.com/v1/api/jobs/it/search/1").mock(
        return_value=httpx.Response(200, json={"results": []}))
    assert get_adapter("adzuna").fetch(_source("adzuna"), SearchQuery(), client=httpx.Client()) == []
    assert "what" not in route.calls[0].request.url.params and "where" not in route.calls[0].request.url.params


def test_source_keys_api_admin_only(client, superuser_token_headers, normal_user_token_headers) -> None:  # type: ignore[no-untyped-def]
    from searchjob.core.config import settings

    url = f"{settings.API_V1_STR}/settings/sources/keys"
    vault.reset()
    vault.setup("password-test")
    body = {"adzuna_app_id": "id1", "adzuna_app_key": "k1", "jooble_key": "j1", "tavily_key": "t1"}
    assert client.put(url, json=body, headers=normal_user_token_headers).status_code == 403
    r = client.put(url, json=body, headers=superuser_token_headers)
    assert r.json() == {"adzuna": True, "jooble": True, "tavily": True}
    from searchjob.jobs.sources.adzuna import adzuna_keys

    assert adzuna_keys() == ("id1", "k1") and vault.get_secret("api:jooble") == "j1"
    assert client.put(url, json={"jooble_key": ""}, headers=superuser_token_headers).json() == {
        "adzuna": True, "jooble": False, "tavily": True}
    assert vault.get_secret("api:tavily") == "t1"
    assert client.get(url, headers=normal_user_token_headers).json() == {"adzuna": True, "jooble": False,
                                                                          "tavily": True}
    vault.lock()
    # cassaforte bloccata (dopo ogni riavvio): lo stato si legge lo stesso, senza errore 500
    assert client.get(url, headers=superuser_token_headers).json() == {"adzuna": True, "jooble": False,
                                                                       "tavily": True}
    assert client.put(url, json=body, headers=superuser_token_headers).status_code == 409
