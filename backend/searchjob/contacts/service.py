"""Interfaccia pubblica della rubrica (spec Contatti §4–5): un solo posto dove vivono i contatti.

Deduplica nello stesso profilo: stessa email (minuscola) o stesso telefono E.164 → stesso contatto; i campi
vuoti si riempiono, quelli pieni non si sovrascrivono. Stesso nome e azienda con recapiti diversi → solo
una proposta di unione, mai automatica."""

import re
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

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


LINKEDIN = "linkedin"
_LINKEDIN_HOST = re.compile(r"^(?:[a-z]{2,3}\.|www\.)?linkedin\.com$")


def is_valid(values: dict[str, Any], origin: str) -> bool:
    """Una connessione di LinkedIn vale con l'URL del profilo, o con nome e azienda; ogni altra origine vuole
    un'email o un telefono."""
    if origin == LINKEDIN:
        return bool(values.get("linkedin_url") or (values.get("name") and values.get("company_name")))
    return bool(values.get("email") or values.get("phone"))


def normalize_linkedin_url(url: str | None) -> str | None:
    """`it.linkedin.com/in/Nome-X/?trk=…` → `https://www.linkedin.com/in/nome-x`; gli altri indirizzi solo ripuliti."""
    text = (url or "").strip()
    if not text:
        return None
    parts = urlsplit(text if "//" in text else f"https://{text}")
    host = (parts.hostname or "").lower()
    if _LINKEDIN_HOST.match(host):
        return f"https://www.linkedin.com{parts.path.rstrip('/').lower()}"
    return text.rstrip("/")


def contact_known(name: str | None, email: str | None = None, phone: str | None = None,
                  url: str | None = None) -> dict[str, str]:
    """Nome, cognome e recapiti di un contatto come valori noti di una chiamata all'AI: anche un testo libero che li
    cita esce mascherato (spec funzioni §2.1). Il solo nome di battesimo si maschera se c'è anche il cognome."""
    from searchjob.profiles import split_name

    known = {"contatto_nome_completo": name or "", "contatto_email": email or "", "contatto_telefono": phone or "",
             "contatto_url": url or "",
             # «linkedin.com/in/…» scritto senza https né www, come `url_breve` del profilo
             "contatto_url_breve": re.sub(r"^https?://(www\.)?", "", url or "", flags=re.I).rstrip("/")}
    first, surname = split_name(name or "")
    if first and surname:
        known |= {"contatto_nome": first, "contatto_cognome": surname}
    return {k: v for k, v in known.items() if v}


def _person(name: str | None) -> str:
    return " ".join((name or "").lower().split())


class LinkedInIndex:
    """Contatti di un profilo per URL di LinkedIn, email (anche dei contatti uniti) e nome con azienda: un import di
    migliaia di righe cerca i doppioni in memoria, non con una query per riga."""

    def __init__(self, contacts: list[Contact]) -> None:
        self.url: dict[str, Contact] = {}
        self.email: dict[str, Contact] = {}
        self.person: dict[tuple[str, str], Contact] = {}
        for c in contacts:
            self.add(c)

    @classmethod
    def load(cls, session: Session, profile_id: uuid.UUID) -> LinkedInIndex:
        return cls(list(session.exec(select(Contact).where(Contact.profile_id == profile_id))))

    def add(self, c: Contact) -> None:
        if url := normalize_linkedin_url(c.linkedin_url):
            self.url.setdefault(url, c)
        for email in (c.email, *(v for v in (c.alt_values or []) if "@" in v)):
            if email:
                self.email.setdefault(email.lower(), c)
        if (person := _person(c.name)) and (company := _norm(c.company_name)):
            self.person.setdefault((person, company), c)

    def find(self, url: str | None, email: str | None, name: str | None, company: str | None) -> Contact | None:
        """Stesso URL (normalizzato), poi stessa email, poi stesso nome e azienda."""
        if (key := normalize_linkedin_url(url)) and key in self.url:
            return self.url[key]
        if email and email.lower() in self.email:
            return self.email[email.lower()]
        person, firm = _person(name), _norm(company)
        return self.person.get((person, firm)) if person and firm else None


def find_linkedin(session: Session, profile_id: uuid.UUID, *, url: str | None, email: str | None, name: str | None,
                  company: str | None) -> Contact | None:
    """Doppione di una connessione di LinkedIn (regola nuova, solo per l'import: gli altri percorsi usano `find`)."""
    return LinkedInIndex.load(session, profile_id).find(url, email, name, company)


def keep(session: Session, contact: Contact) -> None:
    """L'utente ci ha lavorato (modifica, chiamata, promemoria, email): il contatto non scade più."""
    if contact.expires_at is not None:
        contact.expires_at = None
        session.add(contact)
        session.commit()


NETWORK_ONLY = "solo-rete:"  # in `ContactLink.source_url` del link «linkedin»: i campi che vengono solo dalla rete


def _mark_network_only(session: Session, contact: Contact, other: dict[str, Any]) -> None:
    """Un contatto della rete ritrovato altrove diventa «manuale»: si annota quali campi (tranne il nome) sono solo
    di LinkedIn, perché «Rimuovi la rete» li tolga e lasci il resto (spec §2.1, decisione del 07/12/2026)."""
    if contact.origin != LINKEDIN:
        return
    only = [k for k in FIELDS if k != "name" and getattr(contact, k) and not other.get(k)]
    link = session.exec(select(ContactLink).where(ContactLink.contact_id == contact.id,
                                                  ContactLink.origin == LINKEDIN)).first()
    if link is not None and not link.source_url:
        link.source_url = NETWORK_ONLY + ",".join(only)
        session.add(link)


def upsert_contact(session: Session, profile_id: uuid.UUID, data: ContactIn, link: LinkIn | None, *,
                   commit: bool = True) -> Contact:
    """Con `commit=False` solo flush: il commit lo fa chi chiama (lotto della ricerca, SAVEPOINT per annuncio)."""
    values = _clean(data)
    if not is_valid(values, "manuale"):  # le connessioni di LinkedIn entrano solo da `linkedin_import`
        raise ValueError("Serve almeno un'email o un telefono")
    contact = find(session, profile_id, values["email"], values["phone"])
    if contact is None:
        contact = Contact(profile_id=profile_id, **values)
    else:
        _mark_network_only(session, contact, values)
        for key in FIELDS:
            if values[key] and not getattr(contact, key):
                setattr(contact, key, values[key])
        if contact.origin == LINKEDIN:  # ritrovato da un annuncio, una risposta o a mano: non è più solo della rete
            contact.origin = "manuale"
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
    if drop.origin != LINKEDIN:
        _mark_network_only(session, keep, {k: getattr(drop, k) for k in FIELDS})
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
    if drop.origin != LINKEDIN:  # unito a un contatto nato altrove: non è più solo della rete, torna visibile
        keep.origin = drop.origin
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


def contact_blocked(session: Session, profile_id: uuid.UUID, contact: Contact) -> str | None:
    """Motivo del blocco di un contatto già in rubrica, anche senza email né telefono (connessioni di LinkedIn):
    `blocked_reason` lo ritrova dai recapiti, qui si guarda il contatto stesso."""
    if contact.status == "do_not_contact":
        return "Ha chiesto di non essere contattato"
    if _company_blocks(session, profile_id, contact):
        return "L'azienda è bloccata"
    return blocked_reason(session, profile_id, email=contact.email, phone=contact.phone)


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
