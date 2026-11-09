"""Interfaccia pubblica della rubrica (spec Contatti §4–5): un solo posto dove vivono i contatti.

Deduplica nello stesso profilo: stessa email (minuscola) o stesso telefono E.164 → stesso contatto; i campi
vuoti si riempiono, quelli pieni non si sovrascrivono. Stesso nome e azienda con recapiti diversi → solo
una proposta di unione, mai automatica."""

import uuid
from datetime import UTC, datetime

import phonenumbers
from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.contacts.models import (
    Contact,
    ContactEvent,
    ContactLink,
    ContactReminder,
)

FIELDS = ("name", "role", "company_name", "company_id", "email", "phone", "linkedin_url", "notes")


class ContactIn(BaseModel):
    name: str | None = None
    role: str | None = None
    company_name: str | None = None
    company_id: uuid.UUID | None = None
    email: str | None = None
    phone: str | None = None
    linkedin_url: str | None = None
    notes: str | None = None


class LinkIn(BaseModel):
    origin: str
    job_id: uuid.UUID | None = None
    application_id: uuid.UUID | None = None
    company_id: uuid.UUID | None = None
    source_url: str | None = None


def normalize_phone(value: str | None) -> str | None:
    try:
        number = phonenumbers.parse(value or "", "IT")
    except phonenumbers.NumberParseException:
        return None
    if not phonenumbers.is_possible_number(number):
        return None
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


def _clean(data: ContactIn) -> dict:
    values = {k: (v.strip() if isinstance(v, str) else v) or None for k, v in data.model_dump().items()}
    values["email"] = values["email"].lower() if values["email"] else None
    values["phone"] = normalize_phone(values["phone"]) if values["phone"] else None
    return values


def find(session: Session, profile_id: uuid.UUID, email: str | None, phone: str | None) -> Contact | None:
    keys = [c for c in ((col(Contact.email) == email) if email else None,
                        (col(Contact.phone) == phone) if phone else None) if c is not None]
    for cond in keys:
        if found := session.exec(select(Contact).where(Contact.profile_id == profile_id, cond)).first():
            return found
    return None


def upsert_contact(session: Session, profile_id: uuid.UUID, data: ContactIn, link: LinkIn | None) -> Contact:
    values = _clean(data)
    if not values["email"] and not values["phone"]:
        raise ValueError("Serve almeno un'email o un telefono")
    contact = find(session, profile_id, values["email"], values["phone"])
    if contact is None:
        contact = Contact(profile_id=profile_id, **values)
    else:
        for key in FIELDS:
            if values[key] and not getattr(contact, key):
                setattr(contact, key, values[key])
        contact.updated_at = datetime.now(UTC)
    session.add(contact)
    session.flush()
    if link is not None:
        session.add(ContactLink(contact_id=contact.id, **link.model_dump()))
    session.commit()
    session.refresh(contact)
    return contact


def _norm(text: str | None) -> str:
    from searchjob.companies.dedup import normalize_name

    return normalize_name(text or "")


def merge_proposals(session: Session, profile_id: uuid.UUID) -> list[tuple[Contact, Contact]]:
    seen: dict[tuple[str, str], Contact] = {}
    out: list[tuple[Contact, Contact]] = []
    for c in session.exec(select(Contact).where(Contact.profile_id == profile_id).order_by(col(Contact.created_at))):
        key = (" ".join((c.name or "").lower().split()), _norm(c.company_name))
        if not key[0] or not key[1]:
            continue
        if key in seen:
            out.append((seen[key], c))
        else:
            seen[key] = c
    return out


def merge(session: Session, keep: Contact, drop: Contact) -> Contact:
    """Unione scelta dall'utente: campi vuoti presi da `drop`, link, eventi e promemoria spostati."""
    for key in FIELDS:
        if not getattr(keep, key) and getattr(drop, key):
            setattr(keep, key, getattr(drop, key))
    if drop.status == "do_not_contact":
        keep.status = "do_not_contact"
    keep.expires_at = None if keep.expires_at is None or drop.expires_at is None else max(keep.expires_at,
                                                                                          drop.expires_at)
    for model in (ContactLink, ContactEvent, ContactReminder):
        for row in session.exec(select(model).where(model.contact_id == drop.id)):  # type: ignore[attr-defined]
            row.contact_id = keep.id
            session.add(row)
    session.flush()
    session.delete(drop)
    keep.updated_at = datetime.now(UTC)
    session.add(keep)
    session.commit()
    session.refresh(keep)
    return keep


def title(contact: Contact) -> str:
    return contact.name or contact.email or contact.phone or "Contatto"


def set_status(session: Session, profile: object, contact: Contact, status: str) -> Contact:
    """«Non contattare» vale anche per l'azienda del contatto (blocco permanente delle spontanee)."""
    contact.status = status
    contact.updated_at = datetime.now(UTC)
    if status == "do_not_contact":
        contact.expires_at = None  # il blocco va ricordato
    session.add(contact)
    session.commit()
    if status == "do_not_contact" and contact.company_id:
        from searchjob.companies.exclusions import block
        from searchjob.companies.models import Company

        company = session.get(Company, contact.company_id)
        if company is not None:
            block(session, profile, company, "do_not_contact")
    session.refresh(contact)
    return contact


def blocked_reason(session: Session, profile_id: uuid.UUID, email: str | None = None,
                   phone: str | None = None) -> str | None:
    contact = find(session, profile_id, (email or "").lower() or None, normalize_phone(phone) if phone else None)
    if contact is None:
        return None
    if contact.status == "do_not_contact":
        return "Ha chiesto di non essere contattato"
    if contact.company_id:
        from searchjob.companies.models import CompanyBlock

        if session.exec(select(CompanyBlock).where(CompanyBlock.profile_id == profile_id,
                                                   CompanyBlock.company_id == contact.company_id)).first():
            return "L'azienda è bloccata"
    return None
