"""Interfaccia pubblica degli Appunti (spec Appunti §4). Gli appunti non vanno mai all'AI.

Salvataggio con controllo di versione (due schede: la seconda viene rifiutata, niente perdite silenziose);
al primo salvataggio di un nuovo giorno italiano il contenuto precedente diventa una versione giornaliera;
versioni oltre i 30 giorni cancellate; il ripristino salva prima la versione attuale."""

import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlmodel import Session, col, delete, select

from searchjob.notes.models import Note, NoteVersion

ROME = ZoneInfo("Europe/Rome")
KEEP_DAYS = 30
MAX_CHARS = 200_000


class VersionConflict(Exception):
    def __init__(self, current: Note) -> None:
        super().__init__("Il foglio è stato modificato in un'altra scheda")
        self.current = current


def _day(value: datetime) -> date:
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).astimezone(ROME).date()


def get_note(session: Session, profile_id: uuid.UUID) -> Note:
    note = session.exec(select(Note).where(Note.profile_id == profile_id)).first()
    if note is None:
        note = Note(profile_id=profile_id)
        session.add(note)
        session.commit()
        session.refresh(note)
    return note


def _keep(session: Session, note: Note, day: date, content: str) -> None:
    row = session.exec(select(NoteVersion).where(NoteVersion.note_id == note.id, NoteVersion.day == day)).first()
    if row is None:
        session.add(NoteVersion(note_id=note.id, day=day, content=content))
    else:
        row.content = content
        session.add(row)


def save(session: Session, profile_id: uuid.UUID, content: str, version: int, now: datetime | None = None) -> Note:
    now = now or datetime.now(UTC)
    note = get_note(session, profile_id)
    if version != note.version:
        raise VersionConflict(note)
    if note.content.strip() and note.updated_at and _day(note.updated_at) < _day(now):
        day = _day(note.updated_at)  # versione del giorno precedente, una sola per giorno
        if session.exec(select(NoteVersion).where(NoteVersion.note_id == note.id, NoteVersion.day == day)).first() is None:
            session.add(NoteVersion(note_id=note.id, day=day, content=note.content))
    note.content, note.version, note.updated_at = content[:MAX_CHARS], note.version + 1, now
    session.add(note)
    session.commit()
    session.refresh(note)
    return note


def versions(session: Session, note: Note, now: datetime | None = None) -> list[NoteVersion]:
    since = _day(now or datetime.now(UTC)) - timedelta(days=KEEP_DAYS)
    return list(session.exec(select(NoteVersion).where(NoteVersion.note_id == note.id, NoteVersion.day >= since)
                             .order_by(col(NoteVersion.day).desc())))


def prune(session: Session, now: datetime | None = None) -> int:
    since = _day(now or datetime.now(UTC)) - timedelta(days=KEEP_DAYS)
    result = session.exec(delete(NoteVersion).where(col(NoteVersion.day) < since))  # type: ignore[call-overload]
    session.commit()
    return result.rowcount or 0


def restore(session: Session, note: Note, day: date, now: datetime | None = None) -> Note:
    now = now or datetime.now(UTC)
    old = session.exec(select(NoteVersion).where(NoteVersion.note_id == note.id, NoteVersion.day == day)).first()
    if old is None:
        raise LookupError("Versione non trovata")
    if note.content.strip():
        _keep(session, note, _day(now), note.content)  # prima si salva la versione attuale
    note.content, note.version, note.updated_at = old.content, note.version + 1, now
    session.add(note)
    session.commit()
    session.refresh(note)
    return note


# collegamenti: interfaccia pubblica (spec Appunti §5)
from searchjob.notes.links import (  # noqa: E402,F401
    LinkView,
    all_links,
    drop_orphans,
    link,
    links_for,
    targets,
    view,
)
from searchjob.notes.links import status as link_status  # noqa: E402,F401
