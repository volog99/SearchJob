"""Operazioni lunghe in background con stato persistito (analisi, invii, ricerche)."""

import threading
import time
import traceback
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import JSON, Column
from sqlmodel import Field, Session, SQLModel, select

MAX_ATTEMPTS = 3
_registry: dict[str, Callable[[dict], dict]] = {}


def _now() -> datetime:
    return datetime.now(UTC)


class Task(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    kind: str = Field(index=True, max_length=100)
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(default="queued", index=True, max_length=20)
    progress: int = 0
    error: str | None = None
    attempts: int = 0
    result: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    run_after: datetime = Field(default_factory=_now)
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


def register(kind: str, fn: Callable[[dict], dict]) -> None:
    _registry[kind] = fn


def is_registered(kind: str) -> bool:
    return kind in _registry


def _engine() -> Any:
    from searchjob.core.db import engine

    return engine


def submit(kind: str, payload: dict) -> Task:
    with Session(_engine()) as s:
        task = Task(kind=kind, payload=payload)
        s.add(task)
        s.commit()
        s.refresh(task)
        return task


def requeue(task_id: uuid.UUID) -> Task | None:
    with Session(_engine()) as s:
        task = s.get(Task, task_id)
        if task is None:
            return None
        task.status, task.error, task.attempts, task.run_after = "queued", None, 0, _now()
        s.add(task)
        s.commit()
        s.refresh(task)
        return task


def running_count() -> int:
    """Task in esecuzione in questo momento (per un riavvio che non li interrompa)."""
    with Session(_engine()) as s:
        return len(s.exec(select(Task.id).where(Task.status == "running")).all())


def recover_interrupted() -> int:
    """All'avvio: i task rimasti «running» (processo fermato a metà) tornano in coda."""
    with Session(_engine()) as s:
        stuck = list(s.exec(select(Task).where(Task.status == "running")).all())
        for task in stuck:
            task.status, task.run_after, task.updated_at = "queued", _now(), _now()
            s.add(task)
        s.commit()
    return len(stuck)


def _run_one(task_id: uuid.UUID) -> None:
    with Session(_engine()) as s:
        task = s.get(Task, task_id)
        assert task is not None
        task.status, task.attempts, task.updated_at = "running", task.attempts + 1, _now()
        s.add(task)
        s.commit()
        fn = _registry.get(task.kind)
        try:
            if fn is None:
                raise LookupError(f"Tipo di operazione sconosciuto: {task.kind}")
            task.result, task.status, task.progress = fn(dict(task.payload)), "done", 100
        except httpx.TransportError as exc:
            if task.attempts < MAX_ATTEMPTS:
                task.status = "queued"
                task.run_after = _now() + timedelta(seconds=2**task.attempts)
            else:
                task.status = "error"
            task.error = f"Errore di rete: {exc}"
        except Exception as exc:  # l'errore resta visibile all'utente con "Riprova"
            task.status, task.error = "error", f"{exc}\n{traceback.format_exc(limit=3)}"
        task.updated_at = _now()
        s.add(task)
        s.commit()


def run_pending(max_tasks: int | None = None, *, ignore_schedule: bool = False) -> int:
    with Session(_engine()) as s:
        q = select(Task.id).where(Task.status == "queued")
        if not ignore_schedule:
            q = q.where(Task.run_after <= _now())
        ids = list(s.exec(q.order_by(Task.created_at)).all())  # type: ignore[arg-type]
    ids = ids[:max_tasks] if max_tasks else ids
    for task_id in ids:
        _run_one(task_id)
    return len(ids)


_PERIODIC: list[Callable[[], None]] = []
PERIODIC_EVERY = 60.0


def register_periodic(fn: Callable[[], None]) -> None:
    """Funzione chiamata dal worker circa una volta al minuto (es. ricerca giornaliera)."""
    if fn not in _PERIODIC:
        _PERIODIC.append(fn)


def run_periodic() -> None:
    for fn in list(_PERIODIC):
        try:
            fn()
        except Exception:  # noqa: BLE001 - una pianificazione rotta non deve fermare il worker
            continue


def start_worker(interval: float = 1.0) -> threading.Thread:
    recover_interrupted()

    def loop() -> None:
        last_periodic = time.monotonic()  # primo giro dopo un minuto, non all'avvio
        while True:
            try:
                if time.monotonic() - last_periodic >= PERIODIC_EVERY:
                    last_periodic = time.monotonic()
                    run_periodic()
                if run_pending(max_tasks=1) == 0:
                    time.sleep(interval)
            except Exception:
                time.sleep(interval)

    thread = threading.Thread(target=loop, name="searchjob-worker", daemon=True)
    thread.start()
    return thread
