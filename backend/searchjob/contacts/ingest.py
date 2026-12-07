"""Alimentazione della rubrica (spec Contatti §2–3): contatti degli annunci (scadono dopo 90 giorni se non
usati), delle aziende (permanenti), mittenti delle risposte e invii. Solo in locale, senza AI."""

import uuid
from datetime import UTC, datetime, timedelta
from email.utils import parseaddr
from typing import Any

from sqlmodel import Session, select

from searchjob.contacts.models import Contact, ContactEvent
from searchjob.contacts.service import (
    ContactIn,
    LinkIn,
    find,
    normalize_phone,
    upsert_contact,
)

JOB_CONTACT_DAYS = 90


def _group(rows: list[Any]) -> list[ContactIn]:
    """Un referente con al più un'email e un telefono → un solo contatto; altrimenti uno per recapito."""
    people = [r.value for r in rows if r.kind == "person"]
    emails = [r.value for r in rows if r.kind == "email"]
    phones = [r.value for r in rows if r.kind == "phone"]
    if not emails and not phones:
        return []
    if len(people) <= 1 and len(emails) <= 1 and len(phones) <= 1:
        return [ContactIn(name=people[0] if people else None, email=emails[0] if emails else None,
                          phone=phones[0] if phones else None)]
    return [ContactIn(email=e) for e in emails] + [ContactIn(phone=p) for p in phones]


def _ingest(session: Session, profile_id: uuid.UUID, items: list[ContactIn], link: LinkIn,
            expires: datetime | None, *, commit: bool = True) -> list[Contact]:
    out = []
    for data in items:
        existing = find(session, profile_id, (data.email or "").lower() or None, normalize_phone(data.phone))
        contact = upsert_contact(session, profile_id, data, link, commit=commit)
        if expires is None or existing is None:
            contact.expires_at = expires  # nuovo contatto d'annuncio scade; azienda o risposta: permanente
        elif contact.expires_at is not None:  # ritrovato in un altro annuncio: la scadenza si allunga
            current = contact.expires_at if contact.expires_at.tzinfo else contact.expires_at.replace(tzinfo=UTC)
            contact.expires_at = max(current, expires)
        session.add(contact)
        out.append(contact)
    if commit:
        session.commit()
    return out


def ingest_job(session: Session, job: Any, found: list[Any], *, commit: bool = True) -> list[Contact]:
    """Con `commit=False` niente commit: il lotto della ricerca salva tutto in una volta (SAVEPOINT per annuncio)."""
    company = (job.data or {}).get("company")
    items = [i.model_copy(update={"company_name": company}) for i in _group(found)]
    expires = datetime.now(UTC) + timedelta(days=JOB_CONTACT_DAYS)
    return _ingest(session, job.profile_id, items, LinkIn(origin="annuncio", job_id=job.id, source_url=job.url), expires,
                   commit=commit)


def ingest_company(session: Session, company: Any, found: list[Any]) -> list[Contact]:
    items = [i.model_copy(update={"company_name": company.name, "company_id": company.id}) for i in _group(found)]
    url = next((r.source_url for r in found if getattr(r, "source_url", None)), None)
    return _ingest(session, company.profile_id, items,
                   LinkIn(origin="sito_aziendale", company_id=company.id, source_url=url), None)


def record_reply(session: Session, profile: Any, app: Any, sender: str, subject: str, at: datetime) -> Contact | None:
    name, address = parseaddr(sender)
    if "@" not in address:
        return None
    from searchjob.jobs.models import Job

    job = session.get(Job, app.job_id)
    data = ContactIn(name=name or None, email=address, company_name=(job.data or {}).get("company") if job else None)
    contact = upsert_contact(session, profile.id, data,
                             LinkIn(origin="risposta_email", application_id=app.id, job_id=app.job_id))
    contact.expires_at = None  # chi ha risposto resta finché l'utente non lo cancella
    session.add(contact)
    session.add(ContactEvent(contact_id=contact.id, kind="email_ricevuta", at=at, summary=(subject or "")[:1000],
                             application_id=app.id))
    session.commit()
    return contact


def record_sent(session: Session, profile_id: uuid.UUID, email: str, summary: str,
                application_id: uuid.UUID | None = None) -> Contact | None:
    if not email or "@" not in email:
        return None
    contact = upsert_contact(session, profile_id, ContactIn(email=email), None)
    session.add(ContactEvent(contact_id=contact.id, kind="email_inviata", summary=summary[:1000],
                             application_id=application_id))
    session.commit()
    return contact


def _by_email(session: Session, profile_id: uuid.UUID, email: str) -> Contact | None:
    return session.exec(select(Contact).where(Contact.profile_id == profile_id,
                                              Contact.email == (email or "").lower())).first()


def mark_bounced(session: Session, profile_id: uuid.UUID, email: str) -> None:
    if contact := _by_email(session, profile_id, email):
        contact.email_bounced = True
        session.add(contact)
        session.commit()


def mark_do_not_contact(session: Session, profile_id: uuid.UUID, email: str) -> None:
    if contact := _by_email(session, profile_id, email):
        contact.status = "do_not_contact"
        contact.expires_at = None
        session.add(contact)
        session.commit()


def handle_contact_reply(session: Session, profile: Any, msg: Any) -> str | None:
    """Rimbalzi e «non contattare» in risposta alle email inviate dalla rubrica (non solo dalle spontanee)."""
    from searchjob.contacts.service import set_status
    from searchjob.mail.signals import EMAIL, asks_not_to_contact, is_bounce

    def written(contact: Contact) -> bool:
        return session.exec(select(ContactEvent).where(ContactEvent.contact_id == contact.id,
                                                       ContactEvent.kind == "email_inviata")).first() is not None

    name, address = parseaddr(msg.sender)
    if is_bounce(f"{name} {address}", msg.subject):
        found = {e.lower() for e in EMAIL.findall(f"{msg.subject}\n{msg.text}\n{msg.html}")}
        hit = [c for e in found if (c := _by_email(session, profile.id, e)) and written(c)]
        for contact in hit:
            contact.email_bounced = True
            session.add(contact)
        session.commit()
        return "rimbalzo" if hit else None
    contact = _by_email(session, profile.id, address)
    if contact and written(contact) and asks_not_to_contact(msg.subject, msg.text, msg.html):
        set_status(session, profile, contact, "do_not_contact")
        return "non_contattare"
    return None
