import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.api.deps import CurrentUser
from searchjob.core.db import engine
from searchjob.core.task_labels import label_of
from searchjob.core.tasks import Task, requeue
from searchjob.documents.models import Document
from searchjob.profiles.models import Profile

router = APIRouter(prefix="/tasks", tags=["tasks"])
NOT_FOUND = "Operazione non trovata"


def _owner_id(s: Session, task: Task) -> uuid.UUID | None:
    """Proprietario del task, ricavato dal profilo o dal documento nel payload."""
    try:
        if pid := task.payload.get("profile_id"):
            profile = s.get(Profile, uuid.UUID(pid))
        elif did := task.payload.get("document_id"):
            doc = s.get(Document, uuid.UUID(did))
            profile = s.get(Profile, doc.profile_id) if doc else None
        else:
            return None
    except (ValueError, TypeError):
        return None
    return profile.owner_id if profile else None


def _visible_task(task_id: uuid.UUID, user: CurrentUser) -> Task:
    with Session(engine) as s:
        task = s.get(Task, task_id)
        if task is None or (not user.is_superuser and _owner_id(s, task) != user.id):
            raise HTTPException(404, NOT_FOUND)
    return task


class TaskOut(BaseModel):
    id: uuid.UUID
    kind: str
    label: str
    status: str
    progress: int
    detail: str | None
    steps: list[dict[str, Any]]
    error: str | None
    updated_at: datetime


@router.get("/active", response_model=list[TaskOut])
def active_tasks(user: CurrentUser) -> list[TaskOut]:
    """Pannello «Attività»: lavori in coda o in corso dell'utente, più quelli finiti negli ultimi 2 minuti."""
    recent = datetime.now(UTC) - timedelta(minutes=2)
    with Session(engine) as s:
        rows = s.exec(select(Task).where(col(Task.status).in_(("queued", "running")) | (col(Task.updated_at) >= recent))
                      .order_by(col(Task.created_at).desc()).limit(50)).all()
        owners = {t.id: _owner_id(s, t) for t in rows}  # un proprietario per task, non due (P10)
        mine = [t for t in rows if owners[t.id] == user.id or user.is_superuser and owners[t.id] is None]
    return [TaskOut(id=t.id, kind=t.kind, label=label_of(t.kind), status=t.status, progress=t.progress,
                    detail=t.detail, steps=t.steps or [], error=(t.error or "").split("\n")[0] or None,
                    updated_at=t.updated_at) for t in mine]


@router.get("/{task_id}", response_model=Task)
def get_task(task_id: uuid.UUID, user: CurrentUser) -> Task:
    return _visible_task(task_id, user)


@router.post("/{task_id}/retry", response_model=Task)
def retry_task(task_id: uuid.UUID, user: CurrentUser) -> Task:
    _visible_task(task_id, user)
    task = requeue(task_id)
    if task is None:
        raise HTTPException(409, "Si riprova solo un'attività non riuscita")
    return task
