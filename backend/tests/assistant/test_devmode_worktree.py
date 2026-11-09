"""Worktree, suite, Applica e Annulla su un repository git finto (mai sul progetto vero)."""

import subprocess
from pathlib import Path

import pytest

from searchjob.assistant.devmode import worktree as wt


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=T", "-c", "user.email=t@example.com", *args],
                          capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    remote = tmp_path / "remoto.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
    r = tmp_path / "progetto"
    subprocess.run(["git", "init", "-q", "-b", "main", str(r)], check=True)
    (r / "backend" / "tests").mkdir(parents=True)
    (r / "backend" / "tests" / "test_ok.py").write_text("def test_ok():\n    assert True\n")
    (r / "app.txt").write_text("versione 1\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-qm", "inizio")
    _git(r, "remote", "add", "origin", str(remote))
    _git(r, "push", "-q", "origin", "main")  # solo il test prepara il remoto; l'app non fa mai push
    return r


def _change(repo: Path, cid: str, text: str = "versione 2\n", red: bool = False) -> tuple[Path, str]:
    path, base = wt.create(repo, cid)
    (path / "app.txt").write_text(text)
    if red:
        (path / "backend" / "tests" / "test_ok.py").write_text("def test_ok():\n    assert False\n")
    return path, base


def test_apply_creates_restore_point_and_merges(repo: Path) -> None:
    path, base = _change(repo, "c1")
    assert (repo / "app.txt").read_text() == "versione 1\n"  # il codice in esecuzione non cambia
    suite = wt.run_suite(path)
    assert suite.ok, suite.summary
    summary = wt.summarize(path, base)
    assert summary.files == ["app.txt"] and "versione 2" in summary.diff
    tag = wt.apply(repo, "c1", suite_ok=True)
    assert tag.startswith("ripristino-") and (repo / "app.txt").read_text() == "versione 2\n"
    assert _git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "personalizzazioni"
    assert ".devmode" not in _git(repo, "status", "--porcelain")


def test_apply_refuses_dirty_repo(repo: Path) -> None:
    _change(repo, "c2")
    (repo / "app.txt").write_text("modifica a mano non salvata\n")
    with pytest.raises(wt.DevModeError, match="non salvate"):
        wt.apply(repo, "c2", suite_ok=True)
    assert _git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "main"


def test_apply_refuses_red_suite(repo: Path) -> None:
    path, _ = _change(repo, "c3", red=True)
    suite = wt.run_suite(path)
    assert not suite.ok and "assert False" in suite.summary
    with pytest.raises(wt.DevModeError, match="test"):
        wt.apply(repo, "c3", suite_ok=suite.ok)


def test_apply_twice_refused(repo: Path) -> None:
    path, base = _change(repo, "c4")
    wt.summarize(path, base)
    wt.apply(repo, "c4", suite_ok=True)
    with pytest.raises(wt.DevModeError, match="già"):
        wt.apply(repo, "c4", suite_ok=True)


def test_undo_restores_and_only_on_personalizzazioni(repo: Path) -> None:
    path, base = _change(repo, "c5")
    wt.summarize(path, base)
    with pytest.raises(wt.DevModeError):
        wt.undo(repo, "ripristino-inesistente")
    tag = wt.apply(repo, "c5", suite_ok=True)
    wt.undo(repo, tag)
    assert (repo / "app.txt").read_text() == "versione 1\n"
    _git(repo, "switch", "-q", "main")
    with pytest.raises(wt.DevModeError, match="personalizzazioni"):
        wt.undo(repo, tag)


def test_never_pushes_and_discard_cleans(repo: Path) -> None:
    before = _git(repo, "ls-remote", "origin")
    path, base = _change(repo, "c6")
    wt.summarize(path, base)
    wt.apply(repo, "c6", suite_ok=True)
    assert _git(repo, "ls-remote", "origin") == before
    other, _ = _change(repo, "c7")
    wt.discard(repo, "c7")
    assert not other.exists() and "dev/c7" not in _git(repo, "branch", "--list")
