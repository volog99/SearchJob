"""Modelli dell'indagine: cancellazione a cascata, cache per profilo, chiave del soggetto (spec §4.5, §12)."""

import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

import searchjob
from searchjob.inquiry.models import Inquiry, InquiryEvidence, InquirySubject
from searchjob.inquiry.types import Evidence, InquiryOut, Report, Subject
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile


def _profile(db: Session) -> Profile:
    user = User(email=f"indagine-{uuid.uuid4().hex[:12]}@example.com", hashed_password="x")
    db.add(user)
    db.flush()
    profile = Profile(owner_id=user.id, name="Indagine")
    db.add(profile)
    db.flush()
    return profile


def _subject(db: Session, profile: Profile, kind: str = "azienda", inquiry: Inquiry | None = None) -> InquirySubject:
    subject = InquirySubject(profile_id=profile.id, subject_key=uuid.uuid4().hex, kind=kind,
                             inquiry_id=inquiry.id if inquiry else None,
                             sources=[{"site": "motore", "status": "letta"}])
    db.add(subject)
    db.flush()
    db.add(InquiryEvidence(subject_id=subject.id, n=1, category="dipendenti", site="glassdoor.it",
                           excerpt="Stipendio puntuale.", url="https://glassdoor.it/x"))
    db.flush()
    return subject


def _ids(db: Session, model: type) -> set[uuid.UUID]:
    db.expire_all()
    return set(db.exec(select(model.id)).all())  # type: ignore[attr-defined]


def _world(db: Session) -> tuple[Profile, Job, Inquiry, uuid.UUID, uuid.UUID, uuid.UUID]:
    """Profilo, annuncio, indagine e gli id (presi prima di cancellare) di indagine, azienda e persona."""
    profile = _profile(db)
    job = Job(profile_id=profile.id, data={"company": "Acme Finta Srl"})
    db.add(job)
    db.flush()
    inquiry = Inquiry(profile_id=profile.id, job_id=job.id, status="pronta")
    db.add(inquiry)
    db.flush()
    company = _subject(db, profile)
    person = _subject(db, profile, kind="persona", inquiry=inquiry)
    inquiry.subject_ids = [str(company.id), str(person.id)]
    db.commit()
    return profile, job, inquiry, inquiry.id, company.id, person.id


def test_deleting_the_inquiry_removes_the_person_but_keeps_the_company_cache(db: Session) -> None:
    _profile_, _job, inquiry, _inquiry_id, company, person = _world(db)
    db.delete(inquiry)
    db.commit()
    assert person not in _ids(db, InquirySubject) and company in _ids(db, InquirySubject)
    evidence = db.exec(select(InquiryEvidence.subject_id)).all()
    assert person not in evidence and company in evidence


def test_deleting_the_job_removes_inquiry_and_person_evidence(db: Session) -> None:
    _profile_, job, _inquiry, inquiry, company, person = _world(db)
    db.delete(job)
    db.commit()
    assert inquiry not in _ids(db, Inquiry)
    assert person not in _ids(db, InquirySubject) and company in _ids(db, InquirySubject)


def test_deleting_the_profile_removes_everything(db: Session) -> None:
    profile, _job, _inquiry, inquiry, company, person = _world(db)
    db.delete(profile)
    db.commit()
    assert inquiry not in _ids(db, Inquiry)
    assert not {company, person} & _ids(db, InquirySubject)
    assert not {company, person} & set(db.exec(select(InquiryEvidence.subject_id)).all())


def test_same_subject_once_per_profile_but_separate_between_profiles(db: Session) -> None:
    key = Subject(kind="azienda", name="Acme Finta Srl").key()
    one, two = _profile(db), _profile(db)
    db.add(InquirySubject(profile_id=one.id, subject_key=key, kind="azienda"))
    db.add(InquirySubject(profile_id=two.id, subject_key=key, kind="azienda"))
    db.commit()
    db.add(InquirySubject(profile_id=one.id, subject_key=key, kind="azienda"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_subject_key_ignores_case_accents_and_punctuation() -> None:
    a = Subject(kind="azienda", name="Caffè Rossi S.p.A.", domain="www.Rossi.it")
    b = Subject(kind="azienda", name="caffe rossi spa", domain="rossi.it")
    assert a.key() == b.key() and len(a.key()) == 64
    assert a.key() != Subject(kind="agenzia", name="Caffè Rossi S.p.A.", domain="rossi.it").key()
    assert a.key() != Subject(kind="azienda", name="Caffè Rossi S.p.A.").key()
    mario = Subject(kind="persona", name="Mario Finto", employer="Acme")
    assert mario.key() != Subject(kind="persona", name="Mario Finto", employer="Altra").key()


def test_empty_values_do_not_break_the_types() -> None:
    assert Subject(kind="azienda", name="").key()
    assert Report().model_dump()["sezioni"]["dipendenti"] == []
    out = InquiryOut(status="in_attesa_conferma", created_at=datetime(2026, 12, 7, 10, tzinfo=UTC))
    assert out.subjects == [] and out.report is None and out.estimate is None
    with pytest.raises(ValueError):
        Evidence(category="notizie", site="x.it", excerpt="a" * 401)
    with pytest.raises(ValueError):
        Report.model_validate({"giudizio": [{"frase": "Senza fonti", "fonti": []}]})


def test_migrations_have_a_single_head() -> None:
    """La migrazione dell'indagine segue l'ultima di `main`: due teste fermano `alembic upgrade head`."""
    versions = Path(searchjob.__file__).parent / "alembic" / "versions"
    revs: set[str] = set()
    downs: set[str] = set()
    for path in versions.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        revs |= set(re.findall(r"^revision\s*=\s*['\"]([^'\"]+)", text, re.M))
        downs |= set(re.findall(r"^down_revision\s*=\s*['\"]([^'\"]+)", text, re.M))
    assert len(revs) >= 90 and len(revs - downs) == 1, f"teste delle migrazioni: {sorted(revs - downs)}"
