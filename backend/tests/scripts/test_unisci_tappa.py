"""`scripts/unisci-tappa.sh` eseguito davvero su un clone git finto, con un `gh` finto (nessuna rete): dopo l'unione
toglie il worktree pulito del branch della PR ovunque sia (errore J2-8), mai uno con modifiche né il checkout
principale."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.updates.gitrepo import commit, git, make_repos

SCRIPT = Path(__file__).parents[3] / "scripts" / "unisci-tappa.sh"
BRANCH = "tappa-finta"
GH = f"""#!/usr/bin/env bash
case "$*" in
  *"--jq .state"*) echo OPEN ;;
  *statusCheckRollup*) echo 8 ;;
  *headRefName*) echo {BRANCH} ;;
  *) exit 0 ;;
esac
"""


def _bash() -> str | None:
    if os.name != "nt":
        return shutil.which("bash")
    git_exe = shutil.which("git")  # Git Bash e non il bash di WSL, che non vede C:\
    found = [p / "bin" / "bash.exe" for p in Path(git_exe).resolve().parents] if git_exe else []
    return next((str(b) for b in found if b.exists()), None)


BASH = _bash()
pytestmark = pytest.mark.skipif(BASH is None, reason="bash non disponibile")


@pytest.fixture
def app(tmp_path: Path) -> Path:
    app, _ = make_repos(tmp_path)
    git(app, "checkout", "-q", "-b", BRANCH)
    commit(app, "tappa.txt", "lavoro\n", "Lavoro della tappa")
    git(app, "checkout", "-q", "main")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(GH, encoding="utf-8", newline="\n")
    (bin_dir / "gh").chmod(0o755)
    return app


def _run(app: Path) -> str:
    env = {**os.environ, "PATH": f"{app.parent / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}"}
    out = subprocess.run([BASH or "", str(SCRIPT), "7"], cwd=app, env=env, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=120, check=False)
    return out.stdout + out.stderr


def test_clean_worktree_of_the_pr_branch_removed_wherever_it_is(app: Path) -> None:
    beside = app.parent / "app-tappa"  # accanto al repo, fuori da .claude/worktrees (come SearchJob-j2)
    git(app, "worktree", "add", "-q", str(beside), BRANCH)
    out = _run(app)
    assert "worktree rimossi 1" in out, out
    assert not beside.exists() and app.exists()
    assert BRANCH not in git(app, "branch", "--list")


def test_worktree_with_changes_is_left(app: Path) -> None:
    beside = app.parent / "app-tappa"
    git(app, "worktree", "add", "-q", str(beside), BRANCH)
    (beside / "tappa.txt").write_text("modifica non salvata\n", encoding="utf-8")
    out = _run(app)
    assert "ha modifiche, lasciato" in out and "worktree rimossi 0" in out, out
    assert (beside / "tappa.txt").read_text(encoding="utf-8") == "modifica non salvata\n"
