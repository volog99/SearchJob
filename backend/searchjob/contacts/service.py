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
    wanted = {v for v in (email, phone) if v}
    if wanted:  # recapiti di contatti uniti
        for c in session.exec(select(Contact).where(Contact.profile_id == profile_id, Contact.alt_values != "[]")):
            if wanted & set(c.alt_values or []):
                return c
    return None


def keep(session: Session, contact: Contact) -> None:
    """L'utente ci ha lavorato (modifica, chiamata, promemoria, email): il contatto non scade più."""
    if contact.expires_at is not None:
        contact.expires_at = None
        session.add(contact)
        session.commit()


def upsert_contact(session: Session, profile_id: uuid.UUID, data: ContactIn, link: LinkIn | None, *,
                   commit: bool = True) -> Contact:
    """Con `commit=False` solo flush: il commit lo fa chi chiama (lotto della ricerca, SAVEPOINT per annuncio)."""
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
    if commit:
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
            first = seen[key]
            if str(c.id) not in (first.not_same_as or []) and str(first.id) not in (c.not_same_as or []):
                out.append((first, c))
        else:
            seen[key] = c
    return out


def merge(session: Session, keep: Contact, drop: Contact) -> Contact:  # noqa: PLR0912
    """Unione scelta dall'utente: campi vuoti presi da `drop`, link, eventi e promemoria spostati."""
    alt = list(dict.fromkeys([*(keep.alt_values or []), *(drop.alt_values or [])]))
    for key in ("email", "phone"):  # recapiti diversi: nessuno si perde
        value = getattr(drop, key)
        if value and getattr(keep, key) and getattr(keep, key) != value and value not in alt:
            alt.append(value)
    keep.alt_values = alt
    for key in (*FIELDS, "tie_strength", "recontact_weeks"):  # CRM compreso: il promemoria «risentirsi» resta
        if not getattr(keep, key) and getattr(drop, key):
            setattr(keep, key, getattr(drop, key))
    # le proposte scartate restano scartate, e un indirizzo che rimbalza resta segnato. Limite: il segno vale per
    # `email`; se l'indirizzo che rimbalza finisce in `alt_values` (l'altro contatto ne ha già uno) il segno si perde
    keep.not_same_as = [i for i in dict.fromkeys([*(keep.not_same_as or []), *(drop.not_same_as or [])])
                        if i not in (str(keep.id), str(drop.id))]
    if drop.email_bounced and keep.email == drop.email:
        keep.email_bounced = True
    from searchjob.notes.service import move_links

    move_links(session, "contact", drop.id, keep.id)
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


def _domain(email: str | None) -> str | None:
    from searchjob.jobs.scam import FREE_MAIL

    domain = (email or "").lower().rpartition("@")[2]
    return domain if domain and domain not in FREE_MAIL else None


def _company_blocks(session: Session, profile_id: uuid.UUID, contact: Contact) -> list:
    from searchjob.companies.dedup import normalize_name
    from searchjob.companies.models import CompanyBlock

    domain, name = _domain(contact.email), normalize_name(contact.company_name or "")
    conds = [c for c in ((CompanyBlock.company_id == contact.company_id) if contact.company_id else None,
                         (CompanyBlock.domain == domain) if domain else None,
                         (CompanyBlock.name_norm == name) if name else None) if c is not None]
    if not conds:
        return []
    from sqlalchemy import or_

    return list(session.exec(select(CompanyBlock).where(CompanyBlock.profile_id == profile_id,
                                                        CompanyBlock.reason == "do_not_contact", or_(*conds))))


def set_status(session: Session, _profile: object, contact: Contact, status: str) -> Contact:
    """«Non contattare» vale anche per l'azienda del contatto (CT §6): scheda azienda, dominio dell'email (non
    webmail) o nome. «Riattiva» toglie anche quei blocchi."""
    from searchjob.companies.dedup import normalize_name
    from searchjob.companies.models import CompanyBlock

    contact.status = status
    contact.updated_at = datetime.now(UTC)
    contact.expires_at = None  # il contatto è stato gestito: va ricordato
    session.add(contact)
    session.commit()
    existing = _company_blocks(session, contact.profile_id, contact)
    if status == "do_not_contact" and not existing:
        domain, name = _domain(contact.email), normalize_name(contact.company_name or "")
        if contact.company_id or domain or name:
            session.add(CompanyBlock(profile_id=contact.profile_id, company_id=contact.company_id, domain=domain,
                                     name_norm=name, reason="do_not_contact"))
    elif status == "normal":
        for row in existing:
            session.delete(row)
    session.commit()
    session.refresh(contact)
    return contact


def blocked_reason(session: Session, profile_id: uuid.UUID, email: str | None = None,
                   phone: str | None = None) -> str | None:
    for pid in _owner_profiles(session, profile_id):
        if reason := _blocked_in(session, pid, email, phone):
            return reason
    return None


def _blocked_in(session: Session, profile_id: uuid.UUID, email: str | None, phone: str | None) -> str | None:
    from searchjob.companies.models import CompanyBlock

    email = (email or "").lower() or None
    contact = find(session, profile_id, email, normalize_phone(phone) if phone else None)
    if contact is not None and contact.status == "do_not_contact":
        return "Ha chiesto di non essere contattato"
    if contact is not None and _company_blocks(session, profile_id, contact):
        return "L'azienda è bloccata"
    domain = _domain(email)
    if domain and session.exec(select(CompanyBlock).where(CompanyBlock.profile_id == profile_id,
                                                          CompanyBlock.domain == domain)).first():
        return "L'azienda è bloccata"
    return None


def dismiss_merge(session: Session, a: Contact, b: Contact) -> None:
    """«Non sono la stessa persona»: la proposta di unione non torna più."""
    a.not_same_as = [*(a.not_same_as or []), str(b.id)]
    b.not_same_as = [*(b.not_same_as or []), str(a.id)]
    session.add_all([a, b])
    session.commit()


def _owner_profiles(session: Session, profile_id: uuid.UUID) -> list[uuid.UUID]:
    """Profili dello stesso utente: la casella di invio è una sola, quindi il blocco vale per tutti."""
    from searchjob.profiles.models import Profile

    profile = session.get(Profile, profile_id)
    if profile is None:
        return [profile_id]
    ids = list(session.exec(select(Profile.id).where(Profile.owner_id == profile.owner_id)))
    return [profile_id, *(i for i in ids if i != profile_id)]


def for_application(session: Session, profile_id: uuid.UUID, application_id: uuid.UUID,
                    job_id: uuid.UUID | None) -> list[Contact]:
    """Contatti con email legati a una candidatura o al suo annuncio (per «Scrivi email» dal confronto offerte).

    Esclusi quelli segnati «Non contattare»."""
    conds = [col(ContactLink.application_id) == application_id]
    if job_id:
        conds.append(col(ContactLink.job_id) == job_id)
    ids = {link.contact_id for cond in conds for link in session.exec(select(ContactLink).where(cond))}
    if not ids:
        return []
    found = session.exec(select(Contact).where(Contact.profile_id == profile_id, col(Contact.id).in_(ids))).all()
    return [c for c in found if c.email and c.status != "do_not_contact"]
