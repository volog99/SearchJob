"""Connessioni di LinkedIn nella rubrica (spec funzioni §2.1, scelta 2b).

Dati di terzi caricati dall'utente: restano nel database locale, segnati `origin="linkedin"` e nascosti dalla vista
normale finché non servono a «Chi conosco qui». Permanenti (`expires_at=None`), si tolgono in blocco con
`remove_network`. I doppioni si cercano con `LinkedInIndex` (URL, email, nome e azienda): un campo pieno non si
sovrascrive, un contatto nato altrove non si riempie e «non contattare» resta.
"""

import uuid
from collections.abc import Sequence
from typing import Literal, Protocol

from pydantic import BaseModel
from sqlmodel import Session, col, delete, func, select

from searchjob.contacts.models import Contact, ContactLink
from searchjob.contacts.service import (
    LINKEDIN,
    NETWORK_ONLY,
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
BATCH = 1000  # righe per commit


class NetworkImportSummary(BaseModel):
    created: int = 0
    merged: int = 0
    skipped: int = 0  # righe senza URL né nome con azienda
    out_of_scope: int = 0  # valide, ma fuori dall'ambito scelto (aziende non tra gli annunci)


def _values(row: LinkedInConnection) -> dict[str, str | None]:
    name = " ".join(p for p in (row.first_name, row.last_name) if p) or None
    email = (row.email or "").strip().lower()
    url = normalize_linkedin_url(row.url)
    return {"name": name and name[:200], "role": row.position and row.position[:200],
            "company_name": row.company and row.company[:300],
            "email": email[:320] if "@" in email and " " not in email else None,
            "linkedin_url": url and url[:500]}


def _known_companies(session: Session, profile_id: uuid.UUID) -> set[str]:
    """Aziende degli annunci (le candidature hanno sempre un annuncio) e delle candidature spontanee."""
    from searchjob.companies.models import Company, Outreach
    from searchjob.jobs.models import Job

    names = [(data or {}).get("company") for data in session.exec(select(Job.data).where(Job.profile_id == profile_id))]
    names += session.exec(select(Company.name).join(Outreach, col(Outreach.company_id) == col(Company.id))
                           .where(Outreach.profile_id == profile_id)).all()
    return {n for n in (_norm(x) for x in names if isinstance(x, str)) if n}


def count_in_scope(session: Session, profile_id: uuid.UUID, rows: Sequence[LinkedInConnection]) -> int:
    """Quante righe valide lavorano in aziende già tra gli annunci: il numero dell'ambito nell'anteprima."""
    known = _known_companies(session, profile_id)
    return sum(1 for row in rows if is_valid(values := _values(row), LINKEDIN)
               and _norm(values["company_name"]) in known)


def network_size(session: Session, profile_id: uuid.UUID) -> int:
    """Contatti della rete LinkedIn del profilo (nascosti di serie)."""
    return session.exec(select(func.count()).select_from(Contact).where(
        Contact.profile_id == profile_id, Contact.origin == LINKEDIN)).one()


def import_connections(session: Session, profile_id: uuid.UUID, rows: Sequence[LinkedInConnection],
                       scope: Scope) -> NetworkImportSummary:
    """Scrive le connessioni scelte; una riga senza URL e senza nome con azienda si scarta e si conta."""
    expire = session.expire_on_commit
    session.expire_on_commit = False  # i contatti dell'indice restano validi tra i lotti: niente SELECT per riga
    try:
        return _write(session, profile_id, rows, scope)
    finally:
        session.expire_on_commit = expire


def _write(session: Session, profile_id: uuid.UUID, rows: Sequence[LinkedInConnection],
           scope: Scope) -> NetworkImportSummary:
    index = LinkedInIndex.load(session, profile_id)
    known = _known_companies(session, profile_id) if scope == "known_companies" else None
    linked = set(session.exec(select(ContactLink.contact_id).join(Contact).where(
        Contact.profile_id == profile_id, ContactLink.origin == LINKEDIN)))
    created = merged = skipped = out_of_scope = 0  # contatori locali, assegnati alla fine (regola 10)
    for n, row in enumerate(rows, 1):
        if n % BATCH == 0:  # 30.000 righe: a lotti, non una scrittura per riga (l'id nasce in Python)
            session.commit()
        values = _values(row)
        if not is_valid(values, LINKEDIN):
            skipped += 1
            continue
        if known is not None and _norm(values["company_name"]) not in known:
            out_of_scope += 1
            continue
        contact = index.find(values["linkedin_url"], values["email"], values["name"], values["company_name"])
        if contact is None:
            contact = Contact(profile_id=profile_id, origin=LINKEDIN, expires_at=None, name=values["name"],
                              role=values["role"], company_name=values["company_name"], email=values["email"],
                              linkedin_url=values["linkedin_url"])
            created += 1
        else:
            # un contatto nato altrove non si riempie: «Rimuovi la rete LinkedIn» non potrebbe ripulirlo (spec §2.1)
            for key in _FIELDS if contact.origin == LINKEDIN else ():
                if values[key] and not getattr(contact, key):
                    setattr(contact, key, values[key])
            merged += 1
        session.add(contact)
        index.add(contact)
        if contact.id not in linked:
            session.add(ContactLink(contact_id=contact.id, origin=LINKEDIN))
            linked.add(contact.id)
    session.commit()
    return NetworkImportSummary(created=created, merged=merged, skipped=skipped, out_of_scope=out_of_scope)


def remove_network(session: Session, profile_id: uuid.UUID) -> int:
    """«Rimuovi la rete LinkedIn»: via i contatti importati (con link, eventi e promemoria, in CASCADE); i contatti
    nati altrove restano ma perdono il segno della rete. I collegamenti degli appunti rimasti orfani li toglie la
    pulizia giornaliera (`notes.links.drop_orphans`), come per «Elimina» sul singolo contatto."""
    ids = list(session.exec(select(Contact.id).where(Contact.profile_id == profile_id, Contact.origin == LINKEDIN)))
    # i contatti ritrovati altrove restano «manuali» col link di provenienza, ma senza i campi solo di LinkedIn
    for contact, link in session.exec(select(Contact, ContactLink).join(ContactLink).where(
            Contact.profile_id == profile_id, Contact.origin != LINKEDIN, ContactLink.origin == LINKEDIN)):
        saved = link.source_url or ""
        if saved.startswith(NETWORK_ONLY):  # era della rete: il link resta, i campi di LinkedIn no
            for key in saved[len(NETWORK_ONLY):].split(","):
                if key in _FIELDS and key != "name":
                    setattr(contact, key, None)
            link.source_url = None
            session.add_all([contact, link])
        else:  # nato altrove e solo incrociato dall'import: perde il segno della rete
            session.delete(link)
    if ids:
        session.exec(delete(Contact).where(col(Contact.id).in_(ids)))
    session.commit()
    return len(ids)
