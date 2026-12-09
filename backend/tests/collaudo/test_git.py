"""Stato git del collaudo (spec «PR unite e aggiornamenti»): PR unite «qui» e «su GitHub», novità, riavvio, SHA di
avvio letto una volta, senza git tutto None, opzione sconosciuta (129) riprovata senza, stderr e URL mai nel log,
fetch solo con uno stream collegato e al massimo ogni 5 minuti, hash e revisioni senza processi, git finto."""

import json
import subprocess
import threading
from pathlib import Path

import pytest

from searchjob import collaudo
from searchjob.api.routes import collaudo as route
from searchjob.collaudo import git
from searchjob.core.config import settings

SPY = "SPIA-credenziale-c4d2"


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=x", "-c", "user.email=x@example.invalid",
                           "-c", "commit.gpgsign=false", *args], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _commit(repo: Path, message: str) -> str:
    _git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Repo finto: uno squash «(#12)» in HEAD, un merge «#13» solo in origin/main."""
    path = tmp_path / "repo"
    path.mkdir()
    _git(path, "init", "-q")
    _commit(path, "Inizio: come la #14 (#15) ma diverso")  # falsi positivi: numero non in fondo, niente «Merge»
    _commit(path, "Revert Merge pull request #16")
    base = _commit(path, "Correzione del pannello (#12)")
    other = _git(path, "commit-tree", f"{base}^{{tree}}", "-p", base, "-m", "Merge pull request #13 from x/y")
    _git(path, "update-ref", "refs/remotes/origin/main", other)
    monkeypatch.setattr(git, "ROOT", path)
    return path


def test_merged_here_and_on_github_and_news(repo: Path) -> None:
    git.start()
    assert git.merged_prs() == {12: "qui", 13: "github"}
    assert git.news() == 1 and not git.restart_needed()


def test_head_read_once_then_restart_needed(repo: Path) -> None:
    git.start()
    start = git.start_sha()
    _commit(repo, "Altra correzione (#15)")
    git.refresh()
    assert git.start_sha() == start
    assert git.merged_prs() == {12: "qui", 13: "github", 15: "github"}  # 15 non è nel programma acceso
    assert git.restart_needed() and git.snapshot().riavvia
    assert git.snapshot().da_riavviare == [15]  # 13 è solo su GitHub, 15 è già in HEAD


def test_without_git_everything_none(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(git, "ROOT", tmp_path)  # cartella che non è un repo
    git.start()
    assert git.start_sha() is None and git.snapshot() == collaudo.Git(unite=None, novita=None, riavvia=False)

    def missing(*_args: object, **_kwargs: object) -> None:
        raise FileNotFoundError("git")

    monkeypatch.setattr(git.subprocess, "run", missing)
    git.forget()
    git.start()
    git.refresh()
    git.fetch()
    assert git.merged_prs() is None and git.news() is None and not git.restart_needed()


def test_unknown_option_retried_without(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def fake_run(args: list[str], timeout: float = git.READ_TIMEOUT) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, git.USAGE_ERROR if len(calls) == 1 else 0, "", "")

    monkeypatch.setattr(git, "_run", fake_run)
    git.fetch()
    assert "--no-write-fetch-head" in calls[0] and "--no-write-fetch-head" not in calls[1]
    assert calls[1][-2:] == ["origin", "main"]


def test_fetch_error_never_logged(repo: Path, caplog: pytest.LogCaptureFixture,
                                  capfd: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    """Il fetch fallisce con URL e credenziale in stderr e stdout: nessuno dei due arriva al log."""
    git.start()
    real = git._run
    fetched: list[list[str]] = []

    def failing(args: list[str], timeout: float = git.READ_TIMEOUT) -> subprocess.CompletedProcess[str] | None:
        if "fetch" not in args:
            return real(args, timeout)
        fetched.append(args)
        message = f"fatal: unable to access 'https://utente:{SPY}@127.0.0.1:1/x.git/'"
        return subprocess.CompletedProcess(["git", *args], 1, stdout=message, stderr=message)

    monkeypatch.setattr(git, "_run", failing)
    with caplog.at_level("DEBUG"):
        git._fetch_and_refresh()
    out, err = capfd.readouterr()
    assert fetched and SPY not in caplog.text and SPY not in out and SPY not in err
    assert git.merged_prs() == {12: "qui", 13: "github"}  # fetch fallito: resta lo stato di prima


def test_maybe_fetch_only_with_a_stream_and_throttled(monkeypatch: pytest.MonkeyPatch) -> None:
    done = threading.Event()
    runs: list[int] = []

    def fake_fetch() -> None:
        runs.append(1)
        with git._lock:
            git._fetching = False
        done.set()

    clock = [1000.0]
    monkeypatch.setattr(git, "_fetch_and_refresh", fake_fetch)
    monkeypatch.setattr(git.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(git, "start_sha", lambda: "a" * 40)
    monkeypatch.setattr(settings, "COLLAUDO_FETCH", True)
    assert not git.maybe_fetch()  # nessuno stream collegato
    git.stream_opened()
    monkeypatch.setattr(settings, "COLLAUDO_FETCH", False)
    assert not git.maybe_fetch()
    monkeypatch.setattr(settings, "COLLAUDO_FETCH", True)
    monkeypatch.setattr(settings, "COLLAUDO_GIT_FINTO", "git-finto.json")
    assert not git.maybe_fetch()
    monkeypatch.setattr(settings, "COLLAUDO_GIT_FINTO", None)
    assert git.maybe_fetch()
    assert done.wait(5)
    assert not git.maybe_fetch()  # meno di 5 minuti
    clock[0] += git.FETCH_EVERY + 1
    done.clear()
    assert git.maybe_fetch() and done.wait(5)
    git.stream_closed()
    clock[0] += git.FETCH_EVERY + 1
    assert not git.maybe_fetch() and len(runs) == 2


def test_hash_and_revisions_start_no_process(repo: Path, reg: Path, docs: Path,
                                             monkeypatch: pytest.MonkeyPatch) -> None:
    git.start()
    r = collaudo.open_round(None)

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("processo git avviato")

    monkeypatch.setattr(git.subprocess, "run", refuse)
    assert git.state_hash() == git.state_hash()
    assert set(collaudo.revisions(r)) == {"voci", "missioni", "verdetti", "pr", "git"}


def test_fake_git_rewritten_changes_git_revision(reg: Path, docs: Path, tmp_path: Path,
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    fake = tmp_path / "git-finto.json"
    fake.write_text(json.dumps({"unite": {"12": "qui"}, "novita": 0}), encoding="utf-8")
    monkeypatch.setattr(settings, "COLLAUDO_GIT_FINTO", str(fake))
    collaudo.open_round(None)
    seen, _changed, _retry = route._changes({}, False)
    assert route._changes(seen, False)[1] == []
    fake.write_text(json.dumps({"unite": {"12": "qui", "13": "github"}, "novita": 2}), encoding="utf-8")
    now, changed, _retry = route._changes(seen, False)
    assert changed == ["git"]
    assert git.snapshot() == collaudo.Git(unite={12: "qui", 13: "github"}, novita=2, riavvia=False)
