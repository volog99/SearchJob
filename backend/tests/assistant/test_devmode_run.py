"""Ciclo di una modifica con un agente finto: worktree → agente (con regole di blocco) → suite → riepilogo."""

import shutil as _shutil
import subprocess
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import anyio
import pytest
from sqlmodel import Session, select

from searchjob.assistant.devmode import agent as agent_mod
from searchjob.assistant.devmode import available, run
from searchjob.assistant.devmode.models import DevChange
from searchjob.models import User

pytestmark = pytest.mark.skipif(_shutil.which("bwrap") is None, reason="la suite gira solo nel sandbox bubblewrap")


class FakeDevAgent:
    """Prova una scrittura vietata in data/ e poi una permessa; non chiama nessun modello."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def run(self, task: str, cwd: Path, check: Callable[[str, dict], str | None],
            on_event: Callable[[str], None]) -> None:
        if self.fail:
            raise RuntimeError("agente caduto")
        for rel, text in (("data/rubato.txt", "x"), ("app.txt", f"{task}\n")):
            if reason := check("Write", {"file_path": rel, "content": text}):
                on_event(f"Bloccato: {reason}")
                continue
            (cwd / rel).write_text(text)
            on_event(f"Scritto {rel}")


@pytest.fixture()
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    r = tmp_path / "progetto"
    subprocess.run(["git", "init", "-q", "-b", "main", str(r)], check=True)
    (r / "backend" / "tests").mkdir(parents=True)
    (r / "backend" / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    (r / "app.txt").write_text("versione 1\n")
    git = ["git", "-C", str(r), "-c", "user.name=T", "-c", "user.email=t@example.com"]
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "inizio"], check=True)
    monkeypatch.setattr(available, "REPO", r)
    return r


def _owner(db: Session) -> Any:
    return db.exec(select(User).where(User.is_superuser == True)).first()  # noqa: E712


def test_change_flow_with_fake_agent(db: Session, repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run, "agent_factory", lambda session: FakeDevAgent())
    change = run.start_change(db, _owner(db), "versione 2", queue=False)
    run.run_change_task({"change_id": str(change.id)})
    db.refresh(change)
    assert change.status == "pronta" and change.suite_ok and change.files == ["app.txt"]
    assert any("Bloccato" in line and "data/" in line for line in change.log)
    assert (repo / "app.txt").read_text() == "versione 1\n" and not (repo / "data").exists()


def test_agent_failure_marks_error(db: Session, repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(run, "agent_factory", lambda session: FakeDevAgent(fail=True))
    change = run.start_change(db, _owner(db), "rompi", queue=False)
    run.run_change_task({"change_id": str(change.id)})
    db.refresh(change)
    assert change.status == "errore" and "agente caduto" in (change.reason or "")


def test_recover_interrupted_change(db: Session, repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(run, "agent_factory", lambda session: calls.append("x") or FakeDevAgent())
    change = DevChange(requested_by=_owner(db).id, task="a metà", status="in_corso", started_at=datetime.now(UTC))
    db.add(change)
    db.commit()
    run.run_change_task({"change_id": str(change.id)})  # il task torna in coda dopo un riavvio
    db.refresh(change)
    assert change.status == "errore" and "interrott" in (change.reason or "") and calls == []
    assert run.run_change_task({"change_id": str(uuid.uuid4())}) == {"saltata": True}


def test_sdk_hook_denies_with_reason() -> None:
    hook = agent_mod.make_hook(lambda name, args: "vietato" if name == "Bash" else None, lambda line: None)
    denied = anyio.run(hook, {"tool_name": "Bash", "tool_input": {"command": "git push"}}, "t1", {})
    assert denied["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert denied["hookSpecificOutput"]["permissionDecisionReason"] == "vietato"
    allowed = anyio.run(hook, {"tool_name": "Read", "tool_input": {"file_path": "x.py"}}, "t2", {})
    assert allowed["hookSpecificOutput"]["permissionDecision"] == "allow"
