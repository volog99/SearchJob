"""Se dopo «Applica» la nuova versione non parte, scripts/avvio.sh torna da solo al punto di ripristino."""

import subprocess
from pathlib import Path

import pytest

from searchjob.assistant.devmode import rollback
from searchjob.assistant.devmode import worktree as wt


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=T", "-c", "user.email=t@example.com", *args],
                          capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture()
def applied(tmp_path: Path) -> tuple[Path, Path, wt.Applied]:
    repo = tmp_path / "progetto"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    (repo / "app.txt").write_text("versione 1\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "inizio")
    path, base = wt.create(repo, "r1")
    (path / "app.txt").write_text("versione rotta\n")
    result = wt.apply(repo, "r1", suite_ok=True, head=wt.summarize(path, base).head)
    data = tmp_path / "data"
    data.mkdir()
    rollback.mark_pending(data, result.tag)
    return repo, data, result


def test_rollback_when_new_version_does_not_start(applied: tuple[Path, Path, wt.Applied]) -> None:
    repo, data, _ = applied
    assert (repo / "app.txt").read_text() == "versione rotta\n"
    message = rollback.rollback_if_pending(repo, data)  # l'app non è partita: il file è ancora lì
    assert message and (repo / "app.txt").read_text() == "versione 1\n"
    assert not (data / rollback.PENDING).exists()
    assert rollback.rollback_if_pending(repo, data) is None  # una volta sola


def test_no_rollback_after_successful_start(applied: tuple[Path, Path, wt.Applied]) -> None:
    repo, data, _ = applied
    rollback.clear_pending(data)  # lo fa il lifespan dell'app appena parte
    assert rollback.rollback_if_pending(repo, data) is None
    assert (repo / "app.txt").read_text() == "versione rotta\n"


def test_rollback_only_on_personalizzazioni(applied: tuple[Path, Path, wt.Applied]) -> None:
    repo, data, _ = applied
    _git(repo, "switch", "-q", "main")
    assert rollback.rollback_if_pending(repo, data) is None
    assert not (data / rollback.PENDING).exists() and _git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "main"


def test_avvio_script_syntax() -> None:
    script = Path(__file__).parents[3] / "scripts" / "avvio.sh"
    assert subprocess.run(["bash", "-n", str(script)], check=False).returncode == 0
    assert "devmode.rollback" in script.read_text()
