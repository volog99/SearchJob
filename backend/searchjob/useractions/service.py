"""Registro delle azioni annullabili. Ogni tipo ha il suo inverso, registrato qui: un tipo non registrato non si
scrive nel registro (così nessuna riga resta senza Annulla). Altri moduli aggiungono tipi con `register_kind`."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlmodel import Session, col, select

from searchjob.core import clock
from searchjob.jobs.models import JobMatch
from searchjob.useractions.models import UserAction

LIMIT = 50


class UnknownKind(ValueError):
    pass


class BadPayload(ValueError):
    pass


class AlreadyUndone(Exception):
    pass


class CannotUndo(Exception):
    """Lo stato è cambiato dopo l'azione: il messaggio dice perché, in italiano."""


@dataclass(frozen=True)
class Kind:
    schema: type[BaseModel]
    undo: Callable[[Session, UserAction, Any], None]


_KINDS: dict[str, Kind] = {}


def register_kind(name: str, schema: type[BaseModel], undo: Callable[[Session, UserAction, Any], None]) -> None:
    _KINDS[name] = Kind(schema, undo)


def kinds() -> list[str]:
    return sorted(_KINDS)


class SavedJob(BaseModel):
    job_id: uuid.UUID
    previous_status: str = "nuovo"


def _undo_saved_job(session: Session, action: UserAction, data: SavedJob) -> None:
    match = session.get(JobMatch, data.job_id)
    if match is None or match.profile_id != action.profile_id:
        raise CannotUndo("L'annuncio non c'è più: non c'è niente da annullare.")
    if match.status != "salvato":
        raise CannotUndo("L'annuncio è già cambiato dopo questa azione: non lo tocco.")
    match.status = data.previous_status if data.previous_status in ("nuovo", "scartato") else "nuovo"
    match.saved_at = None
    session.add(match)


register_kind("annuncio_salvato", SavedJob, _undo_saved_job)


def record(session: Session, profile_id: uuid.UUID, kind: str, label: str, payload: dict[str, Any]) -> UserAction:
    spec = _KINDS.get(kind)
    if spec is None:
        raise UnknownKind(kind)
    try:
        clean = spec.schema.model_validate(payload).model_dump(mode="json")
    except ValidationError as exc:
        raise BadPayload(str(exc)) from exc
    action = UserAction(profile_id=profile_id, kind=kind, label=label[:300], payload=clean)
    session.add(action)
    session.commit()
    session.refresh(action)
    return action


def today(session: Session, profile_id: uuid.UUID, now: datetime | None = None) -> list[UserAction]:
    """Le azioni del giorno italiano in corso, dalla più recente."""
    now = now or datetime.now(UTC)
    start = clock.day_start(now)
    rows = session.exec(select(UserAction).where(UserAction.profile_id == profile_id, UserAction.created_at >= start)
                        .order_by(col(UserAction.created_at).desc()).limit(LIMIT)).all()
    return list(rows)


def undo(session: Session, action: UserAction) -> UserAction:
    if action.undone_at is not None:
        raise AlreadyUndone
    spec = _KINDS.get(action.kind)
    if spec is None:
        raise CannotUndo("Questa azione non si può più annullare da qui.")
    spec.undo(session, action, spec.schema.model_validate(action.payload))
    action.undone_at = datetime.now(UTC)
    session.add(action)
    session.commit()
    session.refresh(action)
    return action


def undo_saved_job(session: Session, profile_id: uuid.UUID, job_id: uuid.UUID) -> UserAction:
    """Annulla il salvataggio ancora aperto di quell'annuncio, anche di un giorno prima: l'avviso «Annulla» conosce
    l'annuncio, non la riga del registro."""
    rows = session.exec(select(UserAction).where(UserAction.profile_id == profile_id,
                                                 UserAction.kind == "annuncio_salvato",
                                                 col(UserAction.undone_at).is_(None))
                        .order_by(col(UserAction.created_at).desc())).all()
    for row in rows:
        if str((row.payload or {}).get("job_id")) == str(job_id):
            return undo(session, row)
    raise CannotUndo("Non c'è più niente da annullare.")
