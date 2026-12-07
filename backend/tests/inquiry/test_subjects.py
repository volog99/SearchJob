"""Soggetti di un annuncio (spec §4.2): azienda, agenzia, persona; dominio solo fuori dai portali; partita IVA solo
con T7; annuncio vuoto = nessun soggetto, mai un errore."""

import uuid
from typing import Any

import pytest
from sqlmodel import Session

import searchjob.jobs
from searchjob.inquiry.subjects import subjects_for
from searchjob.jobs.models import Job, JobContact
from searchjob.models import User
from searchjob.profiles.models import Profile


def _job(db: Session, data: dict[str, Any], *, people: tuple[str, ...] = (), url: str | None = None,
         raw_text: str | None = None) -> Job:
    user = User(email=f"soggetti-{uuid.uuid4().hex[:12]}@example.com", hashed_password="x")
    db.add(user)
    db.flush()
    profile = Profile(owner_id=user.id, name="Soggetti")
    db.add(profile)
    db.flush()
    job = Job(profile_id=profile.id, data=data, url=url, raw_text=raw_text)
    db.add(job)
    db.flush()
    db.add_all(JobContact(job_id=job.id, kind="person", value=name) for name in people)
    db.add(JobContact(job_id=job.id, kind="email", value="hr@acme-finta.it"))
    db.commit()  # niente scritture aperte: la pulizia di fine file usa un'altra connessione
    return job


@pytest.fixture
def no_t7(monkeypatch: pytest.MonkeyPatch) -> None:
    """Come prima dell'unione di T7: `jobs/vat.py` non c'è."""
    monkeypatch.delattr(searchjob.jobs, "find_vat", raising=False)
    monkeypatch.setitem(searchjob.jobs._LAZY, "find_vat", "vat_che_non_esiste")


def test_company_with_its_own_site_city_and_person(db: Session, no_t7: None) -> None:
    job = _job(db, {"company": "  Acme Finta Srl ", "apply_url": "https://www.acme-finta.it/lavora-con-noi",
                    "comune": "Bologna"}, people=("Mario Finto",))
    found = subjects_for(db, job)
    assert [(s.kind, s.name, s.domain, s.city, s.employer, s.vat) for s in found] == [
        ("azienda", "Acme Finta Srl", "acme-finta.it", "Bologna", None, None),
        ("persona", "Mario Finto", None, None, "Acme Finta Srl", None),
    ]


def test_portal_url_gives_no_domain(db: Session, no_t7: None) -> None:
    job = _job(db, {"company": "Acme Finta Srl", "url": "https://it.indeed.com/viewjob?jk=1"},
               url="https://www.infojobs.it/x")
    assert [s.domain for s in subjects_for(db, job)] == [None]


def test_agency_posting_for_a_client(db: Session, no_t7: None) -> None:
    job = _job(db, {"company": "Acme Finta Srl", "url": "https://www.randstad.it/offerte-lavoro/x_bologna_1/"},
               people=("Mario Finto",))
    found = subjects_for(db, job)
    assert [(s.kind, s.name, s.domain, s.employer) for s in found] == [
        ("azienda", "Acme Finta Srl", None, None),
        ("agenzia", "Randstad", "randstad.it", None),
        ("persona", "Mario Finto", None, "Randstad"),
    ]


def test_the_company_is_the_agency(db: Session, no_t7: None) -> None:
    job = _job(db, {"company": "Gi Group S.p.A.", "location": "Milano"})
    assert [(s.kind, s.name, s.city) for s in subjects_for(db, job)] == [("agenzia", "Gi Group S.p.A.", "Milano")]


def test_empty_posting_gives_no_subjects(db: Session, no_t7: None) -> None:
    assert subjects_for(db, _job(db, {})) == []
    assert subjects_for(db, _job(db, {"company": None, "url": None})) == []
    found = subjects_for(db, _job(db, {}, people=("Mario Finto", "  ")))
    assert [(s.kind, s.employer) for s in found] == [("persona", None)]


def test_people_are_deduplicated_and_capped(db: Session, no_t7: None) -> None:
    job = _job(db, {"company": "Acme Finta Srl"}, people=("Mario Finto", "mario  finto", "Anna Finta", "Luca Finto"))
    assert [s.name for s in subjects_for(db, job) if s.kind == "persona"] == ["Mario Finto", "Anna Finta"]


def test_vat_only_with_t7(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    job = _job(db, {"company": "Acme Finta Srl", "description": "P.IVA 01234567897"}, raw_text="Testo")
    seen: list[str] = []

    def fake_find_vat(text: str) -> str | None:
        seen.append(text)
        return "01234567897" if "01234567897" in text else None

    monkeypatch.setattr(searchjob.jobs, "find_vat", fake_find_vat, raising=False)
    assert [s.vat for s in subjects_for(db, job)] == ["01234567897"]
    assert seen


def test_vat_at_the_end_of_a_long_posting_is_found(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    long_text = "Descrizione del lavoro. " * 300 + "P.IVA 01234567897"
    job = _job(db, {"company": "Acme Finta Srl", "description": long_text}, raw_text="Altro " * 500 + "fine")
    monkeypatch.setattr(searchjob.jobs, "find_vat",
                        lambda text: "01234567897" if "01234567897" in text else None, raising=False)
    assert [s.vat for s in subjects_for(db, job)] == ["01234567897"]


def test_without_t7_vat_is_none(db: Session, no_t7: None) -> None:
    job = _job(db, {"company": "Acme Finta Srl", "description": "P.IVA 01234567897"})
    assert [s.vat for s in subjects_for(db, job)] == [None]
