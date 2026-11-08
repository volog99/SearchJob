import uuid

from fastapi import APIRouter, HTTPException
from sqlmodel import Session

from searchjob.api.deps import CurrentUser
from searchjob.core.db import engine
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


@router.get("/{task_id}", response_model=Task)
def get_task(task_id: uuid.UUID, user: CurrentUser) -> Task:
    return _visible_task(task_id, user)


@router.post("/{task_id}/retry", response_model=Task)
def retry_task(task_id: uuid.UUID, user: CurrentUser) -> Task:
    _visible_task(task_id, user)
    task = requeue(task_id)
    if task is None:
        raise HTTPException(404, NOT_FOUND)
    return task
