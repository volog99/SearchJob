"""Conservazione (spec Contatti §3): contatti degli annunci senza candidatura scadono a 90 giorni o allo
scarto dell'annuncio; candidatura, risposta e inserimento manuale li rendono permanenti."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from searchjob.applications.models import Application
from searchjob.contacts.cleanup import cleanup, forget_job
from searchjob.contacts.models import Contact, ContactLink
from searchjob.contacts.service import ContactIn, LinkIn, upsert_contact
from searchjob.jobs.contacts import save_contacts
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile


def _setup(db: Session, text: str = "Referente: Mario Finto, hr@ditta-finta.it") -> tuple[Profile, Job, Contact]:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Pulizia {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    job = Job(profile_id=p.id, raw_text=text, data={"title": "Magazziniere", "company": "Ditta Finta"})
    db.add(job)
    db.commit()
    save_contacts(db, job)
    contact = db.exec(select(Contact).where(Contact.profile_id == p.id)).one()
    return p, job, contact


def test_expiry_at_90_days(db: Session) -> None:
    _, _, c = _setup(db)
    cid, now = c.id, datetime.now(UTC)
    cleanup(db, now + timedelta(days=89))
    assert db.get(Contact, cid) is not None
    cleanup(db, now + timedelta(days=91))
    db.expire_all()
    assert db.get(Contact, cid) is None
    assert not db.exec(select(ContactLink).where(ContactLink.contact_id == cid)).all()


def test_discarded_job_forgets_contact(db: Session) -> None:
    from searchjob.jobs.learning import record_discard
    from searchjob.jobs.models import JobMatch

    p, job, c = _setup(db)
    cid = c.id
    match = JobMatch(job_id=job.id, profile_id=p.id, score=40)
    db.add(match)
    db.commit()
    record_discard(db, match, "ruolo", None)  # lo scarto dell'annuncio passa da qui
    db.expire_all()
    assert db.get(Contact, cid) is None
    assert forget_job(db, job.id) == 0


def test_application_makes_contact_permanent(db: Session) -> None:
    p, job, c = _setup(db)
    db.add(Application(profile_id=p.id, job_id=job.id, status="inviata"))
    db.commit()
    cleanup(db, datetime.now(UTC) + timedelta(days=91))
    db.refresh(c)
    assert c.expires_at is None


def test_contact_also_from_company_survives_forget_job(db: Session) -> None:
    p, job, c = _setup(db, "Scrivere a info@ditta-finta.it")
    upsert_contact(db, p.id, ContactIn(email="info@ditta-finta.it"), LinkIn(origin="sito_aziendale"))
    c.expires_at = None  # come fa ingest_company
    db.add(c)
    db.commit()
    forget_job(db, job.id)
    assert db.get(Contact, c.id) is not None


def test_manual_contact_never_deleted(db: Session) -> None:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Manuale {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    c = upsert_contact(db, p.id, ContactIn(phone="333 123 4567"), LinkIn(origin="manuale"))
    cleanup(db, datetime.now(UTC) + timedelta(days=400))
    assert db.get(Contact, c.id) is not None
