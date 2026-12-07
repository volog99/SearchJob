"""Connessioni di LinkedIn nella rubrica (spec funzioni §2.1, scelta 2b).

Dati di terzi caricati dall'utente: restano nel database locale, segnati `origin="linkedin"` e nascosti dalla vista
normale finché non servono a «Chi conosco qui». Permanenti (`expires_at=None`), si tolgono in blocco con
`remove_network`. I doppioni si cercano con `LinkedInIndex` (URL, email, nome e azienda): un campo pieno non si
sovrascrive e «non contattare» resta.
"""

import uuid
from collections.abc import Sequence
from typing import Literal, Protocol

from pydantic import BaseModel
from sqlmodel import Session, col, delete, select

from searchjob.contacts.models import Contact, ContactLink
from searchjob.contacts.service import (
    LINKEDIN,
    LinkedInIndex,
    _norm,
    is_valid,
    normalize_linkedin_url,
)


class LinkedInConnection(Protocol):
    """Una riga di Connections.csv (`profiles.imports.linkedin_connections.LinkedInConnection`): tutto facoltativo."""
    first_name: str | None
    last_name: str | None
    url: str | None
    email: str | None
    company: str | None
    position: str | None


Scope = Literal["all", "known_companies"]  # tutte, o solo chi lavora in aziende già tra annunci e candidature
_FIELDS = ("name", "role", "company_name", "email", "linkedin_url")


class NetworkImportSummary(BaseModel):
    created: int = 0
    merged: int = 0
    skipped: int = 0


def _values(row: LinkedInConnection) -> dict[str, str | None]:
    name = " ".join(p for p in (row.first_name, row.last_name) if p) or None
    email = (row.email or "").strip().lower()
    url = normalize_linkedin_url(row.url)
    return {"name": name and name[:200], "role": row.position and row.position[:200],
            "company_name": row.company and row.company[:300],
            "email": email[:320] if "@" in email and " " not in email else None,
            "linkedin_url": url and url[:500]}


def _known_companies(session: Session, profile_id: uuid.UUID) -> set[str]:
    from searchjob.jobs.models import Job

    names = (data.get("company") for data in session.exec(select(Job.data).where(Job.profile_id == profile_id)))
    return {n for n in (_norm(x) for x in names if isinstance(x, str)) if n}


def import_connections(session: Session, profile_id: uuid.UUID, rows: Sequence[LinkedInConnection],
                       scope: Scope) -> NetworkImportSummary:
    """Scrive le connessioni scelte; una riga senza URL e senza nome con azienda si scarta e si conta."""
    index = LinkedInIndex.load(session, profile_id)
    known = _known_companies(session, profile_id) if scope == "known_companies" else None
    linked = set(session.exec(select(ContactLink.contact_id).join(Contact).where(
        Contact.profile_id == profile_id, ContactLink.origin == LINKEDIN)))
    created = merged = skipped = 0  # contatori locali, assegnati alla fine (regola 10)
    for row in rows:
        values = _values(row)
        if not is_valid(values, LINKEDIN) or (
                known is not None and _norm(values["company_name"]) not in known):
            skipped += 1
            continue
        contact = index.find(values["linkedin_url"], values["email"], values["name"], values["company_name"])
        if contact is None:
            contact = Contact(profile_id=profile_id, origin=LINKEDIN, expires_at=None, name=values["name"],
                              role=values["role"], company_name=values["company_name"], email=values["email"],
                              linkedin_url=values["linkedin_url"])
            created += 1
        else:
            for key in _FIELDS:
                if values[key] and not getattr(contact, key):
                    setattr(contact, key, values[key])
            merged += 1
        session.add(contact)
        session.flush()
        index.add(contact)
        if contact.id not in linked:
            session.add(ContactLink(contact_id=contact.id, origin=LINKEDIN))
            linked.add(contact.id)
    session.commit()
    return NetworkImportSummary(created=created, merged=merged, skipped=skipped)


def remove_network(session: Session, profile_id: uuid.UUID) -> int:
    """«Rimuovi la rete LinkedIn»: via i contatti importati (con link, eventi e promemoria, in CASCADE); i contatti
    nati altrove restano ma perdono il segno della rete. I collegamenti degli appunti rimasti orfani li toglie la
    pulizia giornaliera (`notes.links.drop_orphans`), come per «Elimina» sul singolo contatto."""
    ids = list(session.exec(select(Contact.id).where(Contact.profile_id == profile_id, Contact.origin == LINKEDIN)))
    others = select(Contact.id).where(Contact.profile_id == profile_id)
    session.exec(delete(ContactLink).where(col(ContactLink.origin) == LINKEDIN,
                                           col(ContactLink.contact_id).in_(others)))
    if ids:
        session.exec(delete(Contact).where(col(Contact.id).in_(ids)))
    session.commit()
    return len(ids)
