"""Interfaccia pubblica degli Appunti (spec Appunti §4). Gli appunti non vanno mai all'AI.

Salvataggio con controllo di versione (due schede: la seconda viene rifiutata, niente perdite silenziose);
al primo salvataggio di un nuovo giorno italiano il contenuto precedente diventa una versione giornaliera;
versioni oltre i 30 giorni cancellate; il ripristino salva prima la versione attuale."""

import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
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


def peek_note(session: Session, profile_id: uuid.UUID) -> Note:
    """Il foglio senza scrivere (rotte GET): se non c'è ancora, uno vuoto non salvato."""
    return session.exec(select(Note).where(Note.profile_id == profile_id)).first() or Note(profile_id=profile_id)


def get_note(session: Session, profile_id: uuid.UUID) -> Note:
    note = session.exec(select(Note).where(Note.profile_id == profile_id)).first()
    if note is None:
        note = Note(profile_id=profile_id)
        session.add(note)
        try:
            session.commit()
        except IntegrityError:  # un'altra richiesta l'ha appena creato (due letture insieme): si usa il suo (errore 308)
            session.rollback()
            return session.exec(select(Note).where(Note.profile_id == profile_id)).one()
        session.refresh(note)
    return note


def save(session: Session, profile_id: uuid.UUID, content: str, version: int, now: datetime | None = None) -> Note:
    now = now or datetime.now(UTC)
    note = get_note(session, profile_id)
    session.refresh(note)  # sempre la versione del database, non quella in memoria
    if version != note.version:
        raise VersionConflict(note)
    if note.content.strip() and note.updated_at and _day(note.updated_at) < _day(now):
        day = _day(note.updated_at)  # contenuto di fine giornata, una sola versione «giorno» per giorno
        if session.exec(select(NoteVersion).where(NoteVersion.note_id == note.id, NoteVersion.day == day,
                                                  NoteVersion.kind == "giorno")).first() is None:
            session.add(NoteVersion(note_id=note.id, day=day, kind="giorno", content=note.content))
    result = session.exec(update(Note).where(col(Note.id) == note.id, col(Note.version) == version)  # type: ignore[call-overload]
                          .values(content=content[:MAX_CHARS], version=version + 1, updated_at=now))
    if result.rowcount != 1:  # un altro salvataggio è arrivato nel frattempo
        session.rollback()
        session.refresh(note)
        raise VersionConflict(note)
    session.commit()
    session.refresh(note)
    return note


def versions(session: Session, note: Note, now: datetime | None = None) -> list[NoteVersion]:
    since = _day(now or datetime.now(UTC)) - timedelta(days=KEEP_DAYS)
    return list(session.exec(select(NoteVersion).where(NoteVersion.note_id == note.id, NoteVersion.day >= since)
                             .order_by(col(NoteVersion.day).desc(), col(NoteVersion.created_at).desc())))


def prune(session: Session, now: datetime | None = None) -> int:
    since = _day(now or datetime.now(UTC)) - timedelta(days=KEEP_DAYS)
    result = session.exec(delete(NoteVersion).where(col(NoteVersion.day) < since))  # type: ignore[call-overload]
    session.commit()
    return result.rowcount or 0


def restore(session: Session, note: Note, version_id: uuid.UUID, now: datetime | None = None) -> Note:
    """Il testo attuale diventa una versione «prima del ripristino» (mai sovrascritta): si può annullare."""
    now = now or datetime.now(UTC)
    old = session.get(NoteVersion, version_id)
    if old is None or old.note_id != note.id:
        raise LookupError("Versione non trovata")
    content = old.content  # letto prima di salvare la copia di sicurezza
    if note.content.strip():
        session.add(NoteVersion(note_id=note.id, day=_day(now), kind="prima_del_ripristino", content=note.content,
                                created_at=now))
    note.content, note.version, note.updated_at = content, note.version + 1, now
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
    move_links,
    targets,
    view,
)
from searchjob.notes.links import status as link_status  # noqa: E402,F401
