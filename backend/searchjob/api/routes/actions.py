"""Registro delle azioni e indagine dell'Assistente (spec Fase 9 §M)."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from searchjob.actions import investigate as investigate_mod
from searchjob.actions import service
from searchjob.actions.models import ActionLog
from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.models import Message
from searchjob.profiles.models import Profile

router = APIRouter(prefix="/actions", tags=["actions"])


class LogIn(BaseModel):
    method: str = Field(max_length=10)
    path: str = Field(max_length=300)
    status: int | None = None
    message: str | None = Field(default=None, max_length=2000)
    profile_id: uuid.UUID | None = None


class InvestigateOut(BaseModel):
    causa: str
    soluzione: str
    azione: str | None = None
    fonti: list[dict[str, Any]] = []


@router.post("/log", response_model=ActionLog)
def log_action(body: LogIn, session: SessionDep, user: CurrentUser) -> ActionLog:
    """Chiamata dal frontend dopo ogni azione (POST/PUT/PATCH/DELETE) con il suo esito."""
    # Dopo l'eliminazione di un profilo il suo id non esiste più: l'azione si registra senza profilo.
    profile = session.get(Profile, body.profile_id) if body.profile_id else None
    owned = profile is not None and (profile.owner_id == user.id or user.is_superuser)
    return service.record(session, user_id=user.id, profile_id=body.profile_id if owned else None, method=body.method,
                          path=body.path, status=body.status, message=body.message)


@router.get("/failures", response_model=list[ActionLog])
def list_failures(session: SessionDep, user: CurrentUser, after: datetime | None = None) -> list[ActionLog]:
    """Azioni non riuscite non ancora mostrate (anche quelle dei lavori in background), per l'avviso immediato."""
    return service.failures(session, user.id, after or datetime.now(UTC) - timedelta(hours=1))


@router.post("/{log_id}/seen", response_model=Message)
def mark_seen(log_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    row = session.get(ActionLog, log_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(404, "Azione non trovata")
    row.seen = True
    session.add(row)
    session.commit()
    return Message(message="Ignorata")


@router.get("/{log_id}", response_model=ActionLog)
def get_action(log_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> ActionLog:
    row = session.get(ActionLog, log_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(404, "Azione non trovata")
    return row


@router.post("/{log_id}/investigate", response_model=InvestigateOut)
def investigate(log_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> InvestigateOut:
    """«Indaga»: solo al clic, con il costo mostrato prima; il risultato resta salvato."""
    try:
        return InvestigateOut(**investigate_mod.investigate(session, user.id, log_id, superuser=user.is_superuser))
    except LookupError:
        raise HTTPException(404, "Azione non trovata") from None
    except AllModelsFailed:
        raise HTTPException(502, "AI non disponibile: collega un provider in Impostazioni › Chiavi API") from None
