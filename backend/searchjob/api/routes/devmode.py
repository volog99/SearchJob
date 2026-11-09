import os
import threading
import time
import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Any

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import col, select

from searchjob.api.deps import AdminUser, SessionDep
from searchjob.assistant.devmode import available, rollback, run, worktree
from searchjob.assistant.devmode.models import DevChange
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.settings.service import get_settings, update_settings

router = APIRouter(tags=["devmode"])


class DevModeOut(BaseModel):
    enabled: bool
    available: bool
    reason: str | None


class DevModeIn(BaseModel):
    enabled: bool


def _state(session: SessionDep) -> DevModeOut:
    ok, reason = available.availability(session)
    return DevModeOut(enabled=get_settings(session).dev_mode, available=ok, reason=reason)


@router.get("/settings/dev-mode", response_model=DevModeOut)
def read_dev_mode(session: SessionDep, _admin: AdminUser) -> DevModeOut:
    return _state(session)


@router.put("/settings/dev-mode", response_model=DevModeOut)
def set_dev_mode(body: DevModeIn, session: SessionDep, _admin: AdminUser) -> DevModeOut:
    if body.enabled:
        ok, reason = available.availability(session)
        if not ok:
            raise HTTPException(409, reason or "Modalità sviluppatore non disponibile")
    update_settings(session, {"dev_mode": body.enabled})
    return _state(session)


class DevChangeIn(BaseModel):
    task: str = Field(min_length=5, max_length=4000)


class DevChangeOut(BaseModel):
    id: uuid.UUID
    task: str
    status: str
    reason: str | None
    files: list[str]
    diffstat: str | None
    suite_ok: bool
    suite_summary: str | None
    restore_tag: str | None
    log: list[str]
    restarting: bool = False
    created_at: datetime
    diff: str | None = None


def _enabled(session: SessionDep) -> None:
    if not get_settings(session).dev_mode:
        raise HTTPException(409, "La modalità sviluppatore è spenta: attivala in Impostazioni → Assistente")


def _change(session: SessionDep, change_id: uuid.UUID) -> DevChange:
    _enabled(session)
    change = session.get(DevChange, change_id)
    if change is None:
        raise HTTPException(404, "Modifica non trovata")
    return change


RESTART_WAIT = 120  # secondi massimi di attesa dei task in corso prima del riavvio


def _wait_and_exit(sleep: Callable[[float], None] = time.sleep, exit_fn: Callable[[int], Any] = os._exit,
                   wait: int = RESTART_WAIT) -> None:
    """Esce con codice 3 (scripts/avvio.sh riavvia) solo quando i task in corso sono finiti, o dopo `wait` s."""
    sleep(1.0)  # la risposta HTTP parte prima
    for _ in range(wait):
        if tasks.running_count() == 0:
            break
        sleep(1.0)
    exit_fn(3)


def _restart_later() -> None:
    if settings.RESTART_ON_APPLY:  # scripts/avvio.sh riavvia l'app con il codice nuovo
        threading.Thread(target=_wait_and_exit, daemon=True).start()


def _save(session: SessionDep, change: DevChange, **values: object) -> DevChange:
    for key, value in values.items():
        setattr(change, key, value)
    session.add(change)
    session.commit()
    session.refresh(change)
    return change


@router.post("/dev-changes", response_model=DevChangeOut)
def create_change(body: DevChangeIn, session: SessionDep, admin: AdminUser) -> DevChange:
    _enabled(session)
    return run.start_change(session, admin, body.task)


@router.get("/dev-changes", response_model=list[DevChangeOut])
def list_changes(session: SessionDep, _admin: AdminUser) -> list[DevChangeOut]:
    run.recover(session)
    rows = session.exec(select(DevChange).order_by(col(DevChange.created_at).desc()).limit(30)).all()
    return [DevChangeOut(**{**c.model_dump(), "diff": None}) for c in rows]


@router.get("/dev-changes/{change_id}", response_model=DevChangeOut)
def read_change(change_id: uuid.UUID, session: SessionDep, _admin: AdminUser) -> DevChange:
    return _change(session, change_id)


@router.post("/dev-changes/{change_id}/apply", response_model=DevChangeOut)
def apply_change(change_id: uuid.UUID, session: SessionDep, _admin: AdminUser,
                 background: BackgroundTasks) -> DevChangeOut:
    change = _change(session, change_id)
    if change.status not in ("pronta", "test_rossi"):
        raise HTTPException(409, f"Modifica non applicabile (stato: {change.status})")
    try:
        applied = worktree.apply(available.REPO, change.id.hex, suite_ok=change.suite_ok, head=change.head_sha or "")
    except worktree.DevModeError as exc:
        raise HTTPException(409, str(exc)) from None
    rollback.mark_pending(rollback.data_dir(), applied.tag)  # se la nuova versione non parte, si torna qui
    background.add_task(_restart_later)
    out = _save(session, change, status="applicata", restore_tag=applied.tag, merge_sha=applied.merge)
    return DevChangeOut(**out.model_dump(), restarting=settings.RESTART_ON_APPLY)


@router.post("/dev-changes/{change_id}/undo", response_model=DevChangeOut)
def undo_change(change_id: uuid.UUID, session: SessionDep, _admin: AdminUser,
                background: BackgroundTasks) -> DevChangeOut:
    change = _change(session, change_id)
    if change.status != "applicata" or not change.restore_tag or not change.merge_sha:
        raise HTTPException(409, "Si annulla solo una modifica applicata")
    before = worktree._git(available.REPO, "rev-parse", "HEAD").stdout.strip()
    try:
        worktree.undo(available.REPO, change.restore_tag, change.merge_sha)
    except worktree.DevModeError as exc:
        raise HTTPException(409, str(exc)) from None
    rollback.mark_pending(rollback.data_dir(), before)
    background.add_task(_restart_later)
    out = _save(session, change, status="annullata")
    return DevChangeOut(**out.model_dump(), restarting=settings.RESTART_ON_APPLY)


@router.post("/dev-changes/{change_id}/discard", response_model=DevChangeOut)
def discard_change(change_id: uuid.UUID, session: SessionDep, _admin: AdminUser) -> DevChange:
    change = _change(session, change_id)
    if change.status in ("applicata", "in_corso"):
        raise HTTPException(409, "Una modifica applicata si annulla, una in corso si attende")
    worktree.discard(available.REPO, change.id.hex)
    return _save(session, change, status="scartata")
