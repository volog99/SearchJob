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
