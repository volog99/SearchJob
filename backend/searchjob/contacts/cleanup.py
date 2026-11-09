"""Conservazione della rubrica (spec Contatti §3). Contatti degli annunci senza candidatura né risposta:
via allo scarto dell'annuncio o dopo 90 giorni. Se nel frattempo c'è una candidatura o una risposta, la
scadenza si toglie (in modo pigro, qui) e il contatto resta finché l'utente non lo cancella."""

import time
import uuid
from datetime import UTC, datetime

from sqlmodel import Session, col, select

from searchjob.contacts.models import Contact, ContactEvent, ContactLink

_last_run = 0.0


def _used(session: Session, contact: Contact) -> bool:
    from searchjob.applications.models import Application

    links = session.exec(select(ContactLink).where(ContactLink.contact_id == contact.id)).all()
    if any(link.application_id for link in links):
        return True
    jobs = [link.job_id for link in links if link.job_id]
    if jobs and session.exec(select(Application).where(col(Application.job_id).in_(jobs))).first():
        return True
    return session.exec(select(ContactEvent).where(ContactEvent.contact_id == contact.id,
                                                   ContactEvent.kind == "email_ricevuta")).first() is not None


def _expire(session: Session, contact: Contact) -> bool:
    """True se cancellato; altrimenti la scadenza diventa permanente."""
    if _used(session, contact):
        contact.expires_at = None
        session.add(contact)
        return False
    session.delete(contact)  # link, eventi e promemoria vanno con la cascata
    return True


def forget_job(session: Session, job_id: uuid.UUID) -> int:
    """Scarto dell'annuncio: via i contatti con scadenza che vengono solo da lì."""
    deleted = 0
    ids = {link.contact_id for link in session.exec(select(ContactLink).where(ContactLink.job_id == job_id))}
    for contact in (session.get(Contact, i) for i in ids):
        if contact is None or contact.expires_at is None:
            continue
        others = session.exec(select(ContactLink).where(ContactLink.contact_id == contact.id,
                                                        ContactLink.job_id != job_id)).first()
        if others is None:
            deleted += _expire(session, contact)
    session.commit()
    return deleted


def cleanup(session: Session, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    deleted = 0
    for contact in session.exec(select(Contact).where(Contact.expires_at != None,  # noqa: E711
                                                      Contact.expires_at <= now)).all():  # type: ignore[operator]
        deleted += _expire(session, contact)
    session.commit()
    from searchjob.notes.service import (  # appunti: collegamenti orfani e versioni vecchie
        drop_orphans,
        prune,
    )

    drop_orphans(session)
    prune(session, now)
    return deleted


def daily_cleanup() -> None:
    """Dal worker ogni minuto; lavora al massimo una volta al giorno."""
    global _last_run
    if time.monotonic() - _last_run < 86_400 and _last_run:
        return
    _last_run = time.monotonic()
    from searchjob.core.db import engine

    with Session(engine) as session:
        from searchjob.contacts.backfill import import_existing

        import_existing(session)  # contatti delle fasi precedenti (una volta, poi non trova più nulla)
        cleanup(session)


def _register() -> None:
    from searchjob.core import tasks
    from searchjob.core.config import settings

    if settings.SCHEDULE_SEARCH:
        tasks.register_periodic(daily_cleanup)


_register()
