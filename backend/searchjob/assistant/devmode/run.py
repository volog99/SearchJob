"""Una modifica richiesta all'agente di sviluppo, eseguita come task in background."""

import threading
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, select

from searchjob.ai.models import ProviderConnection
from searchjob.ai.runner import known_values
from searchjob.assistant.devmode import available, policy, worktree
from searchjob.assistant.devmode.agent import ClaudeSdkAgent, DevAgent
from searchjob.assistant.devmode.models import DevChange
from searchjob.core import tasks
from searchjob.core.db import engine
from searchjob.core.vault import vault
from searchjob.models import User
from searchjob.privacy.pseudonymize import PiiMap, pseudonymize
from searchjob.profiles.models import Profile

MAX_LOG = 200
_threads: dict[uuid.UUID, threading.Thread] = {}


def _default_agent(session: Session) -> DevAgent:
    conn = session.exec(select(ProviderConnection).where(ProviderConnection.provider == "anthropic")).first()
    key = vault.get_secret(conn.secret_name) if conn and conn.secret_name else None
    if not key:
        raise RuntimeError("Manca la chiave Anthropic (o la cassaforte è bloccata)")
    return ClaudeSdkAgent(key)


agent_factory: Callable[[Session], DevAgent] = _default_agent


def agent_text(session: Session, user: Any, task: str) -> str:
    """La richiesta va al cloud senza i dati personali noti dei profili dell'utente (regola non negoziabile 1)."""
    known: dict[str, str] = {}
    for profile in session.exec(select(Profile).where(Profile.owner_id == user.id)).all():
        known |= {f"{k}_{profile.id.hex[:6]}": v for k, v in known_values(session, profile.id).items()}
    return pseudonymize(task, PiiMap(), known)


def start_change(session: Session, user: Any, task: str, *, queue: bool = True) -> DevChange:
    change = DevChange(requested_by=user.id, task=task)
    session.add(change)
    session.commit()
    session.refresh(change)
    if queue:  # thread proprio: l'agente può lavorare a lungo e non deve fermare ricerche e candidature
        thread = threading.Thread(target=run_change_task, args=({"change_id": str(change.id)},), daemon=True)
        _threads[change.id] = thread
        thread.start()
    return change


def wait(change_id: uuid.UUID, timeout: float = 60) -> None:
    thread = _threads.get(change_id)
    if thread:
        thread.join(timeout)


def recover(session: Session) -> int:
    """Le modifiche «in corso» senza un thread vivo (app riavviata) diventano «errore»."""
    stuck = [c for c in session.exec(select(DevChange).where(DevChange.status == "in_corso")).all()
             if not (_threads.get(c.id) and _threads[c.id].is_alive())]
    for change in stuck:
        _finish(session, change, "errore", "Modifica interrotta da un riavvio: scartala e richiedila di nuovo")
    return len(stuck)


def _finish(session: Session, change: DevChange, status: str, reason: str | None = None) -> None:
    change.status, change.reason = status, (reason or None) and reason[:1000]
    session.add(change)
    session.commit()


def run_change_task(payload: dict) -> dict:
    with Session(engine) as session:
        change = session.get(DevChange, uuid.UUID(payload["change_id"]))
        if change is None or change.status != "in_corso":
            return {"saltata": True}
        if change.started_at is not None:  # ripreso dopo un riavvio: l'agente non riparte da solo (costa)
            _finish(session, change, "errore", "Modifica interrotta da un riavvio: scartala e richiedila di nuovo")
            return {"interrotta": True}
        change.started_at = datetime.now(UTC)
        session.add(change)
        session.commit()
        repo, cid = available.REPO, change.id.hex

        def log(line: str) -> None:
            change.log = [*change.log, line][-MAX_LOG:]
            session.add(change)
            session.commit()

        try:
            path, change.base = worktree.create(repo, cid)
            requester = session.get(User, change.requested_by)
            text = agent_text(session, requester, change.task) if requester else change.task
            agent_factory(session).run(text, path, lambda n, a: policy.check_tool(n, a, path), log)
            suite = worktree.run_suite(path)
            summary = worktree.summarize(path, change.base)
        except Exception as exc:  # noqa: BLE001 - il worktree resta per l'ispezione
            _finish(session, change, "errore", f"{type(exc).__name__}: {exc}")
            return {"errore": True}
        change.files, change.diffstat, change.diff = summary.files, summary.diffstat, summary.diff
        change.head_sha = summary.head
        change.suite_ok, change.suite_summary = suite.ok, suite.summary
        _finish(session, change, "pronta" if suite.ok else "test_rossi")
        return {"stato": change.status}


tasks.register("devmode.run", run_change_task, lane="interactive")  # compatibilità con task già in coda prima di questa versione
