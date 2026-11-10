"""Calendario, «fatto», convocazioni e promemoria (spec Obblighi §3): nessuna AI, ora italiana."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from searchjob.core import clock
from searchjob.notifications.service import notify
from searchjob.obligations.models import ObligationDone, ObligationNotice, Summons
from searchjob.obligations.rules import ObligationDue, schedule
from searchjob.profiles.preferences import Preferences

OFFSETS = (7, 1, 0)


def done_set(session: Session, profile_id: uuid.UUID) -> set[tuple[str, str, date]]:
    rows = session.exec(select(ObligationDone).where(ObligationDone.profile_id == profile_id)).all()
    return {(r.kind, r.key, r.due_on) for r in rows}


def calendar(session: Session, profile: Any, today: date | None = None) -> list[ObligationDue]:
    prefs = Preferences.model_validate(profile.preferences or {})
    return schedule(prefs.sostegni, done_set(session, profile.id), today or clock.today_rome())


def mark_done(session: Session, profile_id: uuid.UUID, kind: str, key: str, due_on: date,
              done_on: date | None = None) -> None:
    exists = session.exec(select(ObligationDone).where(
        ObligationDone.profile_id == profile_id, ObligationDone.kind == kind, ObligationDone.key == key,
        ObligationDone.due_on == due_on)).first()
    if exists is None:
        session.add(ObligationDone(profile_id=profile_id, kind=kind, key=key, due_on=due_on,
                                   done_on=done_on or clock.today_rome()))
        session.commit()


def undo_done(session: Session, profile_id: uuid.UUID, kind: str, key: str, due_on: date) -> None:
    for row in session.exec(select(ObligationDone).where(
            ObligationDone.profile_id == profile_id, ObligationDone.kind == kind, ObligationDone.key == key,
            ObligationDone.due_on == due_on)).all():
        session.delete(row)
    session.commit()


def _due_items(session: Session, profile: Any, today: date) -> list[tuple[str, str, date, str]]:
    """(ref, testo, giorno, link) di obblighi da fare e convocazioni non fatte."""
    items = [(f"{d.kind}:{d.key}:{d.due_on.isoformat()}", d.title, d.due_on, "/obblighi")
             for d in calendar(session, profile, today) if d.state != "fatto"]
    for s in session.exec(select(Summons).where(Summons.profile_id == profile.id, col(Summons.done).is_(False))):
        when = (s.at if s.at.tzinfo else s.at.replace(tzinfo=UTC)).astimezone(clock.ROME)  # salvata in UTC
        place = f" ({s.place})" if s.place else ""
        items.append((f"summons:{s.id}", f"Convocazione alle {when:%H:%M}{place}", when.date(), "/obblighi"))
    return items


def todo(session: Session, profile: Any, now: datetime | None = None) -> list[tuple[str, str]]:
    """Voci per «Da fare oggi»: 7 giorni prima, 1 giorno prima e il giorno stesso (giorno italiano)."""
    today = clock.today_rome(now)
    out = []
    for _, text, day, link in _due_items(session, profile, today):
        left = (day - today).days
        if left in OFFSETS:
            when = "oggi" if left == 0 else "domani" if left == 1 else f"tra {left} giorni"
            out.append((f"{text} — {when} ({day:%d/%m})", link))
    return out


def send_reminders(session: Session, profile: Any, now: datetime | None = None) -> int:
    """Notifiche dei promemoria, una sola volta per scadenza e anticipo."""
    today, sent = clock.today_rome(now), 0
    for ref, text, day, link in _due_items(session, profile, today):
        left = (day - today).days
        if left not in OFFSETS:
            continue
        session.add(ObligationNotice(profile_id=profile.id, ref=ref, offset_days=left))
        try:
            session.commit()
        except IntegrityError:
            session.rollback()  # già inviato
            continue
        notify(session, profile.id, "obbligo", f"{text[:150]} — {day:%d/%m}", f"{text}: {day:%d/%m/%Y}",
               link=f"{link}#{ref}")  # titolo e link per scadenza: la deduplica delle 24 ore non li accorpa
        sent += 1
    return sent


def add_summons(session: Session, profile_id: uuid.UUID, at: datetime, place: str | None, note: str | None) -> Summons:
    s = Summons(profile_id=profile_id, at=at, place=place, note=note)
    session.add(s)
    session.commit()
    session.refresh(s)
    return s




_last_poll = 0.0


def poll_reminders() -> None:
    """Dal worker: al massimo una volta all'ora, notifiche dei promemoria per i profili con un sostegno."""
    import time

    global _last_poll
    if _last_poll and time.monotonic() - _last_poll < 3600:
        return
    _last_poll = time.monotonic()
    from searchjob.core.db import engine
    from searchjob.profiles.models import Profile

    with Session(engine) as session:
        for profile in session.exec(select(Profile)).all():
            try:
                if (profile.preferences or {}).get("sostegni") or session.exec(
                        select(Summons).where(Summons.profile_id == profile.id)).first():
                    send_reminders(session, profile)
            except Exception:  # noqa: BLE001 - un profilo con dati strani non ferma i promemoria degli altri
                session.rollback()


def _register() -> None:
    from searchjob.core import tasks
    from searchjob.core.config import settings

    if settings.SCHEDULE_SEARCH:
        tasks.register_periodic(poll_reminders)


_register()
