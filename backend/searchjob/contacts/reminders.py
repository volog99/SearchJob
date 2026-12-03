"""Promemoria della rubrica che scadono entro la fine della giornata italiana (regola 57)."""

import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Session, select

from searchjob.contacts.models import Contact, ContactReminder
from searchjob.contacts.service import title

ROME = ZoneInfo("Europe/Rome")


def due_today(session: Session, profile_id: uuid.UUID, now: datetime) -> list[tuple[ContactReminder, str]]:
    local = now.astimezone(ROME)
    end = (local.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).astimezone(UTC)
    rows = session.exec(select(ContactReminder, Contact).join(Contact, Contact.id == ContactReminder.contact_id)
                        .where(Contact.profile_id == profile_id, ContactReminder.done == False)).all()  # noqa: E712
    due = [(r, title(c)) for r, c in rows if (r.due_at if r.due_at.tzinfo else r.due_at.replace(tzinfo=UTC)) < end]
    return sorted(due, key=lambda x: x[0].due_at)


def recontact_due(session: Session, profile_id: uuid.UUID, now: datetime) -> list[tuple[Contact, int]]:
    """«Risentirsi ogni N settimane» (spec connettori e carriera §2.6): scaduto entro oggi dall'ultimo evento, o
    dall'inserimento se non ce ne sono. Senza frequenza o con «Non contattare» il contatto non compare."""
    from searchjob.contacts.crm import last_contacts

    local = now.astimezone(ROME)
    end = (local.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).astimezone(UTC)
    contacts = list(session.exec(select(Contact).where(Contact.profile_id == profile_id,
                                                       Contact.recontact_weeks != None,  # noqa: E711
                                                       Contact.status != "do_not_contact")))
    last = last_contacts(session, [c.id for c in contacts], now)
    due = []
    for c in contacts:
        base = last.get(c.id) or c.created_at
        base = base if base.tzinfo else base.replace(tzinfo=UTC)
        if base + timedelta(weeks=c.recontact_weeks or 0) < end:
            due.append((base, c))
    return [(c, c.recontact_weeks or 0) for _, c in sorted(due, key=lambda x: x[0])]
