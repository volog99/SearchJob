import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.api.deps import CurrentUser
from searchjob.core import tasks
from searchjob.core.db import engine
from searchjob.core.task_labels import label_of
from searchjob.core.tasks import Task, requeue
from searchjob.documents.models import Document
from searchjob.jobs import search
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
    run_after: datetime | None = None  # in coda e rimandata: quando parte (F15)
    profile_id: str | None = None  # di quale profilo è l'attività: la pagina di un altro profilo non la mostra
    saved_search_id: str | None = None  # la ricerca salvata che sta girando («In corso» in Le mie ricerche)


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
                    updated_at=t.updated_at, run_after=t.run_after,
                    profile_id=str(t.payload.get("profile_id") or "") or None,
                    saved_search_id=str(t.payload.get("saved_search_id") or "") or None) for t in mine]


@router.get("/{task_id}", response_model=Task)
def get_task(task_id: uuid.UUID, user: CurrentUser) -> Task:
    return _visible_task(task_id, user)


POSTPONE = timedelta(hours=1)


def _search_task(task_id: uuid.UUID, user: CurrentUser) -> Task:
    """Fermare, rimandare e far partire subito valgono solo per la ricerca degli annunci."""
    task = _visible_task(task_id, user)
    if task.kind != "search.run":
        raise HTTPException(409, "Si può fermare o rimandare solo la ricerca degli annunci")
    return task


def _profile_of(task: Task) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(task.payload.get("profile_id")))
    except ValueError:
        return None


@router.post("/{task_id}/stop", response_model=Task)
def stop_task(task_id: uuid.UUID, user: CurrentUser) -> Task:
    """F15 «Ferma la ricerca»: in coda non parte più; in corso smette alla prossima fonte e tiene gli annunci già
    raccolti e valutati. Una ricerca già finita non si ferma."""
    task = _search_task(task_id, user)
    with Session(engine) as s:
        if task.status == "queued":
            row = s.get(Task, task_id)
            if row is not None and row.status == "queued":
                row.status, row.progress, row.detail = "done", 100, "Fermata prima di partire"
                row.result, row.updated_at = {"fermata": True}, datetime.now(UTC)
                s.add(row)
                s.commit()
                s.refresh(row)
                return row
        elif task.status == "running" and (profile_id := _profile_of(task)):
            search.request_stop(profile_id)
            return task
        elif task.status == "running":
            raise HTTPException(409, "Questa ricerca non ha un profilo valido: non si può fermare")
    raise HTTPException(409, "La ricerca è già finita")


@router.post("/{task_id}/postpone", response_model=Task)
def postpone_task(task_id: uuid.UUID, user: CurrentUser) -> Task:
    """F15 «Rimanda di un'ora»: una ricerca in coda parte tra un'ora; una in corso si ferma (tiene quanto raccolto)
    e se ne mette in coda una nuova tra un'ora. Si annulla con «Parti ora» (`/run-now`)."""
    task = _search_task(task_id, user)
    with Session(engine) as s:
        if task.status == "queued":
            row = s.get(Task, task_id)
            if row is not None and row.status == "queued":
                row.run_after, row.updated_at = datetime.now(UTC) + POSTPONE, datetime.now(UTC)
                s.add(row)
                s.commit()
                s.refresh(row)
                return row
        elif task.status == "running" and (profile_id := _profile_of(task)):
            search.request_stop(profile_id)
            return tasks.submit("search.run", dict(task.payload), delay=POSTPONE.total_seconds())
        elif task.status == "running":
            raise HTTPException(409, "Questa ricerca non ha un profilo valido: non si può rimandare")
    raise HTTPException(409, "La ricerca è già finita")


@router.post("/{task_id}/run-now", response_model=Task)
def run_now(task_id: uuid.UUID, user: CurrentUser) -> Task:
    """Annulla «Rimanda»: la ricerca in coda parte subito."""
    _search_task(task_id, user)
    with Session(engine) as s:
        row = s.get(Task, task_id)
        if row is None or row.status != "queued":
            raise HTTPException(409, "La ricerca è già partita o finita")
        row.run_after, row.updated_at = datetime.now(UTC), datetime.now(UTC)
        s.add(row)
        s.commit()
        s.refresh(row)
        return row


@router.post("/{task_id}/retry", response_model=Task)
def retry_task(task_id: uuid.UUID, user: CurrentUser) -> Task:
    _visible_task(task_id, user)
    task = requeue(task_id)
    if task is None:
        raise HTTPException(409, "Si riprova solo un'attività non riuscita")
    return task
