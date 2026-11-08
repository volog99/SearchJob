import uuid

from fastapi import APIRouter, HTTPException
from sqlmodel import Session

from searchjob.api.deps import CurrentUser
from searchjob.core.db import engine
from searchjob.core.tasks import Task, requeue

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("/{task_id}", response_model=Task)
def get_task(task_id: uuid.UUID, _: CurrentUser) -> Task:
    with Session(engine) as s:
        task = s.get(Task, task_id)
    if task is None:
        raise HTTPException(404, "Operazione non trovata")
    return task


@router.post("/{task_id}/retry", response_model=Task)
def retry_task(task_id: uuid.UUID, _: CurrentUser) -> Task:
    task = requeue(task_id)
    if task is None:
        raise HTTPException(404, "Operazione non trovata")
    return task
