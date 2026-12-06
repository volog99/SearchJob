"""API di «Le mie azioni»: elenco di oggi, registrazione e Annulla. Solo dei profili di chi chiede."""

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.profiles.models import get_owned_profile
from searchjob.useractions import service
from searchjob.useractions.models import UserAction

router = APIRouter(tags=["useractions"])


class UserActionIn(BaseModel):
    kind: str
    label: str
    payload: dict[str, Any] = {}


class UserActionOut(BaseModel):
    id: uuid.UUID
    kind: str
    label: str
    created_at: datetime
    undone: bool


def _out(a: UserAction) -> UserActionOut:
    return UserActionOut(id=a.id, kind=a.kind, label=a.label, created_at=a.created_at, undone=a.undone_at is not None)


@router.get("/profiles/{profile_id}/user-actions", response_model=list[UserActionOut])
def list_user_actions(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[UserActionOut]:
    profile = get_owned_profile(session, user, profile_id)
    return [_out(a) for a in service.today(session, profile.id)]


@router.post("/profiles/{profile_id}/user-actions", response_model=UserActionOut)
def register_user_action(profile_id: uuid.UUID, body: UserActionIn, session: SessionDep,
                         user: CurrentUser) -> UserActionOut:
    profile = get_owned_profile(session, user, profile_id)
    try:
        return _out(service.record(session, profile.id, body.kind, body.label, body.payload))
    except service.UnknownKind:
        raise HTTPException(422, "Questa azione non si può annullare da qui.") from None
    except service.BadPayload:
        raise HTTPException(422, "I dati dell'azione non sono completi.") from None


@router.post("/user-actions/{action_id}/undo", response_model=UserActionOut)
def undo_user_action(action_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> UserActionOut:
    action = session.get(UserAction, action_id)
    if action is None:
        raise HTTPException(404, "Azione non trovata")
    get_owned_profile(session, user, action.profile_id)
    try:
        return _out(service.undo(session, action))
    except service.AlreadyUndone:
        raise HTTPException(409, "Questa azione è già annullata.") from None
    except service.CannotUndo as exc:
        raise HTTPException(409, str(exc)) from None


@router.post("/profiles/{profile_id}/user-actions/saved-jobs/{job_id}/undo", response_model=UserActionOut)
def undo_saved_job(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep,
                   user: CurrentUser) -> UserActionOut:
    """Annulla il salvataggio di un annuncio senza elencare il registro (usato dall'avviso «Annulla»)."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        return _out(service.undo_saved_job(session, profile.id, job_id))
    except service.CannotUndo as exc:
        raise HTTPException(409, str(exc)) from None
