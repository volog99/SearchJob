"""Contatti come CRM (spec connettori e carriera §2.6): chi conosco in un'azienda e richiesta di segnalazione.

All'AI non vanno mai nome, email o telefono del contatto (come in `actions.draft_email`): solo azienda, ruolo del
contatto, annuncio e forza del legame. La bozza resta una bozza: l'invio lo fa l'utente da «Scrivi email»."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, or_
from sqlmodel import Session, col, func, select

from searchjob.contacts.actions import ActionError, faithful_draft
from searchjob.contacts.models import Contact, ContactEvent, ContactLink
from searchjob.contacts.service import _norm, blocked_reason, title

TIES = {1: "conoscente", 2: "buona conoscenza", 3: "legame stretto"}


def last_contacts(session: Session, ids: list[uuid.UUID], now: datetime | None = None) -> dict[uuid.UUID, datetime]:
    """Ultimo contatto di ciascuno, dagli eventi che esistono (email, chiamate, colloqui, note). Gli eventi futuri
    (un colloquio fissato) non sono un contatto già avvenuto."""
    if not ids:
        return {}
    rows = session.exec(select(ContactEvent.contact_id, func.max(ContactEvent.at))
                        .where(col(ContactEvent.contact_id).in_(ids), ContactEvent.at <= (now or datetime.now(UTC)))
                        .group_by(col(ContactEvent.contact_id))).all()
    return {row[0]: row[1] for row in rows}


def _with_company(session: Session, profile_id: uuid.UUID, target: str) -> list[tuple[Contact, str | None]]:
    """Una sola query: contatti del profilo con il nome dell'azienda collegata, già ristretti in SQL a chi ha nel
    nome scritto o in quello dell'azienda tutte le parole del nome cercato. Il confronto esatto lo fa `known_at`."""
    from searchjob.companies.models import Company

    words = [w for w in target.split() if w.isascii()]  # lower() di SQLite conosce solo l'ASCII
    query = (select(Contact, Company.name).outerjoin(Company, col(Company.id) == col(Contact.company_id))
             .where(Contact.profile_id == profile_id, Contact.status != "do_not_contact"))
    if words:
        query = query.where(or_(*(and_(*(func.lower(column).contains(w, autoescape=True) for w in words))
                                  for column in (col(Contact.company_name), col(Company.name)))))
    return [(c, name) for c, name in session.exec(query)]


def known_at(session: Session, profile_id: uuid.UUID, company: str | None) -> list[tuple[Contact, datetime | None]]:
    """Contatti che conosco nell'azienda (nome normalizzato), il legame più forte prima.

    «Conosco» = forza del legame indicata, almeno un evento o un'origine diversa dall'annuncio: il referente
    trovato solo nel testo di un annuncio non è una persona che conosco. Esclusi i «Non contattare»."""
    target = _norm(company)  # nome normalizzato senza forma giuridica (stesso confronto delle unioni)
    if not target:
        return []
    found = [c for c, company_name in _with_company(session, profile_id, target)
             if any(_norm(n) == target for n in (c.company_name, company_name) if n)]
    ids = [c.id for c in found]
    last = last_contacts(session, ids)
    linked = set(session.exec(select(ContactLink.contact_id).where(col(ContactLink.contact_id).in_(ids),
                                                                   ContactLink.origin != "annuncio"))) if ids else set()
    known = [c for c in found if c.tie_strength or c.id in last or c.id in linked]
    known.sort(key=lambda c: (-(c.tie_strength or 0), title(c).lower()))
    return [(c, last.get(c.id)) for c in known]


def referral_draft(session: Session, profile: Any, contact: Contact, job: Any) -> str:
    """Bozza di richiesta di segnalazione per l'annuncio, con verifica di fedeltà."""
    from searchjob.profiles import Sheet

    if reason := blocked_reason(session, profile.id, email=contact.email, phone=contact.phone):
        raise ActionError(409, reason)
    data = job.data or {}
    sheet = Sheet.model_validate(profile.sheet or {})
    payload = {"compito": "richiesta_segnalazione", "azienda": data.get("company") or contact.company_name,
               "ruolo_contatto": contact.role, "annuncio": data.get("title"),
               "legame": TIES.get(contact.tie_strength or 0),
               "profilo": {"basics": sheet.basics.model_dump(exclude_none=True)}}
    return faithful_draft(session, profile, contact, payload, "segnalazione", "Richiesta di segnalazione")
