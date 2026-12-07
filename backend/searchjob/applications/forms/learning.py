"""Stato dell'apprendimento di un modulo di candidatura (spec invio automatico §4.3): gemella di
`jobs/site_learning.py`, ma la chiave è `(ats, tenant)` dell'utente invece della fonte. Una riga, salvata a ogni
passo, così l'apprendimento riprende da dove si era fermato. Gli eventi passano da `clean_text` (niente segreti,
niente query negli indirizzi); nessun valore del profilo."""

import re
import uuid
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from searchjob.applications.forms.models import FormLearning
from searchjob.applications.forms.models import now as _now
from searchjob.core.redact import scrub
from searchjob.profiles.models import Profile

__all__ = ["MAX_EVENTS", "FormLearning", "add_event", "clean_text", "for_key", "start", "update"]

# Come `jobs/site_learning.py` (`MAX_EVENTS`, `EVENT_CHARS`, `clean_text`): copiati e non importati, perché un import
# di un file interno di `jobs` farebbe crescere i confini tra moduli (`tests/test_boundaries.py`).
MAX_EVENTS = 200
EVENT_CHARS = 240
_URL = re.compile(r"(https?://[^\s?#]+)[?#]\S*")


def clean_text(text: str) -> str:
    """Testo di un evento: niente segreti, niente query negli indirizzi."""
    return scrub(_URL.sub(r"\1", text))[:EVENT_CHARS]


def add_event(row: FormLearning, text: str) -> None:
    n = (row.events[-1]["n"] + 1) if row.events else 1
    row.events = [*row.events, {"n": n, "at": _now().isoformat(), "text": clean_text(text)}][-MAX_EVENTS:]


def for_key(session: Session, owner_id: uuid.UUID, ats: str, tenant: str) -> FormLearning | None:
    return session.exec(select(FormLearning).where(FormLearning.owner_id == owner_id, FormLearning.ats == ats,
                                                   FormLearning.tenant == tenant)).first()


def start(session: Session, owner_id: uuid.UUID, profile_id: uuid.UUID, ats: str, tenant: str) -> FormLearning:
    """La riga dell'apprendimento, creata se manca (due avvii insieme: vince il primo, il secondo la rilegge). Il
    profilo deve essere dell'utente."""
    profile = session.get(Profile, profile_id)
    if profile is None or profile.owner_id != owner_id:
        raise LookupError("Profilo non trovato")
    if row := for_key(session, owner_id, ats, tenant):
        return row
    row = FormLearning(owner_id=owner_id, profile_id=profile_id, ats=ats, tenant=tenant)
    session.add(row)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        if found := for_key(session, owner_id, ats, tenant):
            return found
        raise
    session.refresh(row)
    return row


def update(session: Session, owner_id: uuid.UUID, learning_id: uuid.UUID, *, event: str | None = None,
           **changes: Any) -> FormLearning:
    """Una scrittura alla volta, sempre su una riga riletta dell'utente: nessun oggetto lungo che scade dopo il
    commit, nessuna riga di un altro."""
    row = session.exec(select(FormLearning).where(FormLearning.id == learning_id,
                                                  FormLearning.owner_id == owner_id)).first()
    if row is None:
        raise LookupError("Apprendimento del modulo non trovato")
    for key, value in changes.items():
        setattr(row, key, value)
    if event:
        add_event(row, event)
    row.updated_at = _now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return row
