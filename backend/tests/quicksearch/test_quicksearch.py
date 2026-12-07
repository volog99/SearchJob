"""Ricerca veloce (T6, spec §5.1): indice FTS5 su annunci, aziende e contatti, solo del proprio profilo."""

import uuid

from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlmodel import Session, select

from searchjob.companies.models import Company
from searchjob.contacts.models import Contact
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.quicksearch.service import search

API = settings.API_V1_STR


def _profile(db: Session, owner_email: str = settings.FIRST_SUPERUSER) -> Profile:
    owner = db.exec(select(User).where(User.email == owner_email)).one()
    p = Profile(owner_id=owner.id, name=f"Veloce {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _job(db: Session, p: Profile, title: str, **data: str) -> Job:
    job = Job(profile_id=p.id, data={"title": title, **data})
    db.add(job)
    db.commit()
    return job


def test_finds_job_ignoring_accents_and_case(db: Session) -> None:
    p = _profile(db)
    job = _job(db, p, "Magazziniere a Città di Castello", company="Logistica Finta")
    out = search(db, p.id, "citta")
    assert [r["id"] for r in out["jobs"]] == [str(job.id)]
    assert out["jobs"][0]["title"] == "Magazziniere a Città di Castello"
    assert search(db, p.id, "MAGAZZ")["jobs"]  # prefisso, maiuscole


def test_only_own_profile(db: Session) -> None:
    mine, other = _profile(db), _profile(db)
    _job(db, other, "Saldatore esperto")
    assert search(db, mine.id, "saldatore")["jobs"] == []


def test_short_query_does_not_touch_the_database(db: Session) -> None:
    pid = _profile(db).id  # letto prima: dopo il commit l'oggetto si ricarica con una query
    seen: list[str] = []

    def count(*a: object) -> None:
        seen.append("q")

    event.listen(engine, "before_cursor_execute", count)
    try:
        assert search(db, pid, " a ") == {"jobs": [], "companies": [], "contacts": []}
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert seen == []


def test_index_follows_updates_and_deletes(db: Session) -> None:
    p = _profile(db)
    job = _job(db, p, "Cuoco")
    job.data = {"title": "Pizzaiolo"}
    db.add(job)
    db.commit()
    assert search(db, p.id, "cuoco")["jobs"] == []
    assert len(search(db, p.id, "pizzaiolo")["jobs"]) == 1
    db.delete(job)
    db.commit()
    assert search(db, p.id, "pizzaiolo")["jobs"] == []


def test_at_most_eight_per_kind_and_few_queries(db: Session) -> None:
    p = _profile(db)
    for i in range(12):
        _job(db, p, f"Carrellista turno {i}")
    db.add(Company(profile_id=p.id, name="Carrelli Finti Srl", municipality="Bergamo"))
    db.add(Contact(profile_id=p.id, name="Carla Carrellista", company_name="Carrelli Finti"))
    db.add(Contact(profile_id=p.id, name="Carlo Rete", company_name="Carrelli Finti", origin="linkedin"))  # nascosto
    db.commit()
    pid = p.id
    seen: list[str] = []

    def count(*a: object) -> None:
        seen.append("q")

    event.listen(engine, "before_cursor_execute", count)
    try:
        out = search(db, pid, "carrel")
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert len(out["jobs"]) == 8
    assert out["companies"][0]["title"] == "Carrelli Finti Srl"
    assert [c["title"] for c in out["contacts"]] == ["Carla Carrellista"]  # la rete LinkedIn resta nascosta
    assert len(seen) <= 3  # una query per tipo, non una per risultato


def test_odd_input_is_not_fts_syntax(db: Session) -> None:
    p = _profile(db)
    _job(db, p, "Operaio \"generico\"")
    for q in ['"', "AND OR", "x* NEAR(", "-- ;", "'"]:
        search(db, p.id, q)  # nessuna eccezione
    assert search(db, p.id, '"generico')["jobs"]


def test_api_search_and_ownership(client: TestClient, db: Session, superuser_token_headers: dict[str, str],
                                  normal_user_token_headers: dict[str, str]) -> None:
    p = _profile(db)
    _job(db, p, "Autista patente C")
    r = client.get(f"{API}/profiles/{p.id}/search", params={"q": "autista"}, headers=superuser_token_headers)
    assert r.status_code == 200
    assert r.json()["jobs"][0]["title"] == "Autista patente C"
    other = client.get(f"{API}/profiles/{p.id}/search", params={"q": "autista"}, headers=normal_user_token_headers)
    assert other.status_code in (403, 404)
