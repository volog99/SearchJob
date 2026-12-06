import inspect
import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob import main
from searchjob.core.config import settings
from searchjob.jobs.models import Source
from searchjob.jobs.sources import (
    DEFAULT_SOURCES,
    ensure_defaults_for_all,
    get_adapter,
    normalize,
)
from searchjob.jobs.sources.base import RawJob
from searchjob.models import User
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def _raw(**kw: object) -> RawJob:
    return RawJob(source_kind="test", fetched_at=datetime.now(UTC), **kw)  # type: ignore[arg-type]


def test_normalize_extracts_comune_and_salary() -> None:
    job = normalize(_raw(title="  Magazziniere \n ", location="Bergamo (BG), Lombardia",
                         salary_text="RAL 24.000 - 28.000 €"))
    assert job.title == "Magazziniere"
    assert job.comune == "Bergamo"
    assert (job.salary_min, job.salary_max, job.salary_unit) == (24000, 28000, "ral")


def test_normalize_with_empty_fields() -> None:
    job = normalize(_raw())
    assert job.title is None and job.comune is None and job.salary_min is None


def test_unknown_adapter_kind_raises() -> None:
    with pytest.raises(KeyError):
        get_adapter("non_esiste")


def _profile(client: TestClient, headers: dict[str, str], name: str) -> str:
    return client.post(f"{API}/profiles/", json={"name": name}, headers=headers).json()["id"]


def test_default_sources_created_once(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    pid = _profile(client, superuser_token_headers, "Fonti")
    first = client.get(f"{API}/profiles/{pid}/sources", headers=superuser_token_headers).json()
    second = client.get(f"{API}/profiles/{pid}/sources", headers=superuser_token_headers).json()
    kinds = {s["kind"]: s["status"] for s in first}
    assert kinds == {"email_alert": "disattiva", "manual": "attiva", "adzuna": "disattiva", "jooble": "disattiva",
                     "inpa": "disattiva", "gu_concorsi": "disattiva", "agency": "disattiva",
                     "arbeitnow": "disattiva", "remotive": "disattiva", "remoteok": "disattiva",
                     "eures": "attiva", "jobicy": "attiva", "himalayas": "attiva",
                     "weworkremotely": "attiva", "hn_hiring": "attiva"}
    assert len(second) == len(first)


def test_source_crud_ownership(client: TestClient, superuser_token_headers: dict[str, str],
                               normal_user_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h, "Crud")
    body = {"kind": "jsonld", "name": "Azienda", "config": {"url": "https://esempio.it/lavora"}}
    created = client.post(f"{API}/profiles/{pid}/sources", json=body, headers=h)
    assert created.status_code == 200 and created.json()["status"] == "attiva"
    sid = created.json()["id"]
    other = normal_user_token_headers
    assert client.get(f"{API}/profiles/{pid}/sources", headers=other).status_code == 404
    assert client.patch(f"{API}/sources/{sid}", json={"status": "disattiva"}, headers=other).status_code == 404
    assert client.delete(f"{API}/sources/{sid}", headers=other).status_code == 404
    r = client.patch(f"{API}/sources/{sid}", json={"status": "disattiva"}, headers=h)
    assert r.json()["status"] == "disattiva"
    bad = client.post(f"{API}/profiles/{pid}/sources", json={"kind": "boh", "config": {}}, headers=h)
    assert bad.status_code == 422
    assert client.delete(f"{API}/sources/{sid}", headers=h).status_code == 200
    db.expire_all()
    assert db.exec(select(Source).where(Source.name == "Azienda")).first() is None


def _source_count(db: Session, pid: uuid.UUID) -> int:
    db.expire_all()
    return len(db.exec(select(Source).where(Source.profile_id == pid)).all())


def test_new_profile_has_default_sources_before_any_list(client: TestClient, superuser_token_headers: dict[str, str],
                                                         db: Session) -> None:
    """Le fonti predefinite nascono con il profilo (POST), non alla prima lettura (regole 68 e 110)."""
    pid = _profile(client, superuser_token_headers, "Fonti alla nascita")
    assert _source_count(db, uuid.UUID(pid)) == len(DEFAULT_SOURCES)


def test_profile_and_default_sources_are_saved_together(superuser_token_headers: dict[str, str], db: Session,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    """Se le fonti non si salvano non resta un profilo senza fonti fino al riavvio: non nasce nemmeno il profilo."""
    from searchjob.jobs import sources

    broken = (("manual", "Uno", "attiva"), ("manual", "Doppione", "attiva"))  # l'indice unico rifiuta il commit
    monkeypatch.setattr(sources, "DEFAULT_SOURCES", broken)
    name = f"Insieme {uuid.uuid4().hex[:12]}"
    r = TestClient(main.app, raise_server_exceptions=False).post(f"{API}/profiles/", json={"name": name},
                                                                 headers=superuser_token_headers)
    assert r.status_code == 500
    db.expire_all()
    assert db.exec(select(Profile).where(Profile.name == name)).first() is None


def test_list_sources_does_not_write(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    """Un profilo senza fonti (creato prima di questa versione) resta com'è alla GET; le aggiunge l'avvio."""
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Senza fonti {uuid.uuid4().hex[:12]}")  # profilo vuoto
    db.add(p)
    db.commit()
    assert _source_count(db, p.id) == 0
    r = client.get(f"{API}/profiles/{p.id}/sources", headers=superuser_token_headers)
    assert r.status_code == 200 and r.json() == []
    assert _source_count(db, p.id) == 0  # la GET non ha scritto
    ensure_defaults_for_all(db)
    assert _source_count(db, p.id) == len(DEFAULT_SOURCES)
    ensure_defaults_for_all(db)  # la seconda volta non duplica
    assert _source_count(db, p.id) == len(DEFAULT_SOURCES)
    listed = client.get(f"{API}/profiles/{p.id}/sources", headers=superuser_token_headers).json()
    assert {s["kind"] for s in listed} == {k for k, _, _ in DEFAULT_SOURCES}


def test_startup_adds_missing_default_sources(db: Session) -> None:
    """L'avvio aggiunge le fonti predefinite mancanti (profili vecchi, fonti nuove di una versione, ripristino)."""
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Avvio {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    main._add_default_sources()
    assert _source_count(db, p.id) == len(DEFAULT_SOURCES)
    assert "_add_default_sources()" in inspect.getsource(main.lifespan)


def test_switch_off_and_on_keeps_what_needs_fixing(client: TestClient, superuser_token_headers: dict[str, str],
                                                   db: Session) -> None:
    """Spegnere non ripara: riaccesa (o «Annulla»), la ricetta rotta torna da reimparare con il suo motivo."""
    h = superuser_token_headers
    pid = _profile(client, h, "Spegni e riaccendi")
    body = {"kind": "jsonld", "name": "Rotta", "config": {"url": "https://esempio.it/lavora"}}
    sid = client.post(f"{API}/profiles/{pid}/sources", json=body, headers=h).json()["id"]
    source = db.get(Source, uuid.UUID(sid))
    assert source is not None
    source.status, source.last_error = "da_aggiornare", "Il sito è cambiato"
    db.add(source)
    db.commit()
    off = client.patch(f"{API}/sources/{sid}", json={"status": "disattiva"}, headers=h).json()
    assert off["status"] == "disattiva"
    on = client.patch(f"{API}/sources/{sid}", json={"status": "attiva"}, headers=h).json()
    assert (on["status"], on["last_error"]) == ("da_aggiornare", "Il sito è cambiato")
    again = client.patch(f"{API}/sources/{sid}", json={"status": "disattiva"}, headers=h).json()
    assert again["status"] == "disattiva"
    db.expire_all()
    healthy = client.post(f"{API}/profiles/{pid}/sources", json={**body, "name": "Sana"}, headers=h).json()["id"]
    client.patch(f"{API}/sources/{healthy}", json={"status": "disattiva"}, headers=h)
    assert client.patch(f"{API}/sources/{healthy}", json={"status": "attiva"}, headers=h).json()["status"] == "attiva"


def _broken_off(client: TestClient, h: dict[str, str], db: Session, name: str) -> tuple[str, Source]:
    pid = _profile(client, h, name)
    body = {"kind": "jsonld", "name": "Rotta", "config": {"url": "https://esempio.it/lavora"}}
    sid = client.post(f"{API}/profiles/{pid}/sources", json=body, headers=h).json()["id"]
    source = db.get(Source, uuid.UUID(sid))
    assert source is not None
    source.status, source.last_error = "da_aggiornare", "Il sito è cambiato"
    db.add(source)
    db.commit()
    return sid, source


def test_second_switch_off_keeps_the_saved_state(client: TestClient, superuser_token_headers: dict[str, str],
                                                 db: Session) -> None:
    h = superuser_token_headers
    sid, _ = _broken_off(client, h, db, "Doppio spegni")
    for _ in range(2):  # doppio clic o retry
        client.patch(f"{API}/sources/{sid}", json={"status": "disattiva"}, headers=h)
    on = client.patch(f"{API}/sources/{sid}", json={"status": "attiva"}, headers=h).json()
    assert (on["status"], on["last_error"]) == ("da_aggiornare", "Il sito è cambiato")


def test_internal_off_state_is_not_exposed(client: TestClient, superuser_token_headers: dict[str, str],
                                           db: Session) -> None:
    h = superuser_token_headers
    sid, source = _broken_off(client, h, db, "Stato interno")
    client.patch(f"{API}/sources/{sid}", json={"status": "disattiva"}, headers=h)
    db.expire_all()
    assert "spenta_da" in db.get(Source, source.id).config  # type: ignore[union-attr]
    listed = client.get(f"{API}/profiles/{source.profile_id}/sources", headers=h).json()
    assert all("spenta_da" not in s["config"] for s in listed)
    assert "spenta_da" not in client.patch(f"{API}/sources/{sid}", json={"status": "disattiva"},
                                           headers=h).json()["config"]


def test_reactivation_by_other_paths_clears_the_old_off_state(db: Session) -> None:
    from searchjob.jobs.models import clear_off_state

    source = Source(profile_id=uuid.uuid4(), kind="jsonld", status="attiva",
                    config={"url": "x", "spenta_da": {"status": "errore", "last_error": "vecchio"}})
    clear_off_state(source)
    assert source.config == {"url": "x"}
