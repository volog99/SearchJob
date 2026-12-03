"""Alimentazione della rubrica (spec Contatti §2–3): annunci, aziende, risposte, invii. Dati finti."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from searchjob.companies.exclusions import save_companies
from searchjob.companies.models import CompanyCandidate
from searchjob.companies.service import company_contacts
from searchjob.contacts.ingest import (
    mark_bounced,
    mark_do_not_contact,
    record_reply,
    record_sent,
)
from searchjob.contacts.models import Contact, ContactEvent, ContactLink
from searchjob.jobs.contacts import save_contacts
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Ingest {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def _contacts(db: Session, p: Profile) -> list[Contact]:
    return list(db.exec(select(Contact).where(Contact.profile_id == p.id)))


def _job(db: Session, p: Profile, text: str) -> Job:
    job = Job(profile_id=p.id, url="https://ditta-finta.it/lavora/1", raw_text=text,
              data={"title": "Magazziniere", "company": "Ditta Finta Srl", "description": text})
    db.add(job)
    db.commit()
    return job


def test_referent_and_email_become_one_contact_with_expiry(db: Session) -> None:
    p = _profile(db)
    job = _job(db, p, "Inviare il CV. Referente: Mario Finto, hr@ditta-finta.it")
    save_contacts(db, job)
    [c] = _contacts(db, p)
    assert c.name == "Mario Finto" and c.email == "hr@ditta-finta.it" and c.company_name == "Ditta Finta Srl"
    assert c.expires_at is not None and abs(c.expires_at.replace(tzinfo=UTC) - (datetime.now(UTC) + timedelta(days=90))) \
        < timedelta(minutes=5)
    assert db.exec(select(ContactLink).where(ContactLink.contact_id == c.id)).one().job_id == job.id


def test_two_emails_two_contacts(db: Session) -> None:
    p = _profile(db)
    save_contacts(db, _job(db, p, "Scrivere a hr@ditta-finta.it oppure a selezione@ditta-finta.it"))
    assert {c.email for c in _contacts(db, p)} == {"hr@ditta-finta.it", "selezione@ditta-finta.it"}
    assert all(c.name is None for c in _contacts(db, p))


def test_company_contacts_have_no_expiry(db: Session) -> None:
    p = _profile(db)
    [company] = save_companies(db, p, [CompanyCandidate(name="Ditta Finta Srl", domain="ditta-finta.it",
                                                       found_by=["web"])])
    pages = {"https://ditta-finta.it/": '<a href="/contatti">Contatti</a>',
             "https://ditta-finta.it/contatti": "<p>Scrivi a info@ditta-finta.it</p>"}
    company_contacts(db, company, fetch=lambda url: pages.get(url, ""))
    [c] = _contacts(db, p)
    assert c.email == "info@ditta-finta.it" and c.expires_at is None and c.company_id == company.id


def test_reply_removes_expiry_and_logs_event(db: Session) -> None:
    from searchjob.applications.models import Application

    p = _profile(db)
    job = _job(db, p, "Referente: Mario Finto, hr@ditta-finta.it")
    save_contacts(db, job)
    app = Application(profile_id=p.id, job_id=job.id, status="inviata")
    db.add(app)
    db.commit()
    c = record_reply(db, p, app, "Mario Finto <HR@ditta-finta.it>", "Re: candidatura", datetime.now(UTC))
    assert c.expires_at is None
    [ev] = db.exec(select(ContactEvent).where(ContactEvent.contact_id == c.id)).all()
    assert ev.kind == "email_ricevuta" and ev.application_id == app.id and ev.summary == "Re: candidatura"


def test_sent_bounced_and_do_not_contact(db: Session) -> None:
    p = _profile(db)
    record_sent(db, p.id, "info@ditta-finta.it", "Candidatura spontanea")
    [c] = _contacts(db, p)
    assert db.exec(select(ContactEvent).where(ContactEvent.contact_id == c.id)).one().kind == "email_inviata"
    mark_bounced(db, p.id, "INFO@ditta-finta.it")
    mark_do_not_contact(db, p.id, "info@ditta-finta.it")
    db.refresh(c)
    assert c.email_bounced and c.status == "do_not_contact"
    mark_bounced(db, p.id, "sconosciuto@altro.it")  # nessun contatto: nessun errore
