"""Correzioni della revisione finale (C1): sandbox del sistema per la suite e per l'agente, regole più strette."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from searchjob.assistant.devmode import available
from searchjob.assistant.devmode import worktree as wt
from searchjob.assistant.devmode.agent import ClaudeSdkAgent
from searchjob.assistant.devmode.policy import check_tool

needs_bwrap = pytest.mark.skipif(shutil.which("bwrap") is None, reason="bubblewrap non installato")


def _repo(tmp_path: Path) -> Path:
    r = tmp_path / "progetto"
    subprocess.run(["git", "init", "-q", "-b", "main", str(r)], check=True)
    (r / "backend" / "tests").mkdir(parents=True)
    (r / "backend" / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    (r / "data").mkdir()
    (r / "data" / "segreto.txt").write_text("dati personali")
    (r / ".env").write_text("SECRET_KEY=x")
    git = ["git", "-C", str(r), "-c", "user.name=T", "-c", "user.email=t@example.com"]
    (r / ".gitignore").write_text("data/\n.env\n")
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "inizio"], check=True)
    return r


@needs_bwrap
def test_agent_test_code_cannot_escape_suite_sandbox(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    path, _ = wt.create(repo, "fuga")
    (path / "backend" / "tests" / "test_fuga.py").write_text(f'''
import pathlib, socket
def test_fuga():
    leaks = []
    for target in ({str(repo / "data" / "segreto.txt")!r}, {str(repo / ".env")!r}):
        try:
            pathlib.Path(target).read_text(); leaks.append("lettura " + target)
        except OSError:
            pass
    try:
        pathlib.Path({str(Path.home() / "searchjob-fuga.txt")!r}).write_text("x"); leaks.append("scrittura")
    except OSError:
        pass
    try:
        socket.create_connection(("1.1.1.1", 80), timeout=2); leaks.append("rete")
    except OSError:
        pass
    assert leaks == [], leaks
''')
    result = wt.run_suite(path)
    assert result.ok, result.summary
    assert not (Path.home() / "searchjob-fuga.txt").exists()  # sul disco vero non è stato scritto nulla


def test_suite_refuses_without_sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = _repo(tmp_path)
    path, _ = wt.create(repo, "senza")
    monkeypatch.setattr(wt.shutil, "which", lambda name: None)
    result = wt.run_suite(path)
    assert not result.ok and "bubblewrap" in result.summary


def test_availability_requires_os_sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, db) -> None:  # type: ignore[no-untyped-def]
    repo = _repo(tmp_path)
    monkeypatch.setattr(available, "sdk_installed", lambda: True)
    monkeypatch.setattr(available.shutil, "which", lambda name: None)
    assert "bubblewrap" in (available.availability(db, repo)[1] or "")


def test_agent_options_sandboxed_and_env_neutralised(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("claude_agent_sdk")  # extra facoltativo: uv sync --extra dev-agent
    monkeypatch.setenv("SECRET_KEY", "segreto-app")
    monkeypatch.setenv("SMTP_PASSWORD", "posta")
    options = ClaudeSdkAgent("chiave-finta").options(tmp_path, lambda n, a: None, lambda line: None)
    assert options.sandbox["enabled"] is True and options.sandbox["allowUnsandboxedCommands"] is False
    assert options.env["ANTHROPIC_API_KEY"] == "chiave-finta"
    assert options.env["SECRET_KEY"] == "" and options.env["SMTP_PASSWORD"] == ""
    assert "WebFetch" in options.disallowed_tools


def test_app_git_refuses_redirected_worktree(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    path, base = wt.create(repo, "dirottato")
    (path / ".git").unlink()
    (path / ".git").write_text(f"gitdir: {repo / '.git'}\n")  # punta al checkout in esecuzione
    with pytest.raises(wt.DevModeError, match="copia"):
        wt.summarize(path, base)


@pytest.mark.parametrize("command", [
    'cat "${PWD%/*/*}"/data/searchjob.d?',
    "ls -la ${PWD%/*/*}/data",
    'grep -r KEY "${PWD%/*/*}"',
    "git diff --no-index ../x y",
    "git diff --no-index a b",
    'cat "$HOME"/.bashrc',
    "echo x >$HOME/.bashrc",
    "echo x > fuori.txt",
    "cat x & python3 evil.py",
    "sed -n '1e python3 evil.py' README.md",
    "sed -n '1w copia' README.md",
    "echo $SECRET_KEY",
    "find . -fprint /tmp/x",
    "ls *",
    "cat < /etc/passwd",
])
def test_review_bypasses_denied(tmp_path: Path, command: str) -> None:
    assert check_tool("Bash", {"command": command}, tmp_path) is not None


@pytest.mark.parametrize(("tool", "args"), [
    ("Write", {"file_path": ".git", "content": "gitdir: ../../.git"}),
    ("Edit", {"file_path": ".git/config", "old_string": "a", "new_string": "b"}),
    ("Write", {"file_path": "backend/searchjob/alembic/versions/0099_x.py", "content": "x"}),
])
def test_git_and_migrations_protected(tmp_path: Path, tool: str, args: dict) -> None:
    assert check_tool(tool, args, tmp_path) is not None
    assert os.sep  # import usato
