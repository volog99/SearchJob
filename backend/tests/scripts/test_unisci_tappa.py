"""`scripts/unisci-tappa.sh` eseguito davvero su un clone git finto, con un `gh` finto (nessuna rete): dopo l'unione
toglie il worktree pulito del branch della PR ovunque sia (errore J2-8), mai uno con modifiche né il checkout
principale. Unisce le PR di soli documenti con i job pesanti saltati, mai una PR di codice; un solo controllo rosso
si rilancia una volta e, se torna verde, il test finisce in `docs/ottimizzazione/instabili.md` con una PR a parte."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.updates.gitrepo import commit, git, make_repos

SCRIPT = Path(__file__).parents[3] / "scripts" / "unisci-tappa.sh"
BRANCH = "tappa-finta"
GH = f"""#!/usr/bin/env bash
d="$(cd "$(dirname "$0")" && pwd)"
printf '%s\\n' "$*" >> "$d/calls.log"
case "$*" in
  *"--jq .state"*) echo OPEN ;;
  *"--json statusCheckRollup"*) if [ -f "$d/rerun" ]; then cat "$d/rollup2.json"; else cat "$d/rollup.json"; fi ;;
  *headRefName*) echo {BRANCH} ;;
  *headRefOid*) cat "$d/head.txt" 2>/dev/null ;;
  "run view "*"--log-failed"*) cat "$d/log.txt" ;;
  "run view "*attempt*) if [ -f "$d/rerun" ]; then echo 2; else cat "$d/attempt.txt"; fi ;;
  "run rerun "*) touch "$d/rerun" ;;
  "pr list "*) echo 0 ;;
  *) exit 0 ;;
esac
"""
RUN = "https://github.com/o/r/actions/runs/{}/job/1"
HEAVY = ["Backend, tipi, lint e build (ubuntu-latest)", "Backend, tipi, lint e build (windows-latest)"] + [
    f"E2E {os} (giro {g})" for os in ("ubuntu-latest", "windows-latest") for g in (1, 2, 3)]
FLAKY = "tests/catalog/test_x.py::test_a"
LOG = f"Backend (windows-latest)\tcheck.sh\t2026-12-05T09:07:19Z FAILED {FLAKY} - AssertionError: x\n"


def _check(name: str, conclusion: str | None = "SUCCESS", status: str = "COMPLETED") -> dict:
    return {"__typename": "CheckRun", "name": name, "status": status, "conclusion": conclusion,
            "detailsUrl": RUN.format(4242)}


def _rollup(**changed: str) -> list[dict]:
    return [_check(n, changed.get(n, "SUCCESS")) for n in ["Tipo di modifica", "Documenti", *HEAVY]]


DOCS = [_check("Tipo di modifica"), _check("Documenti"),
        _check("Backend, tipi, lint e build (${{ matrix.os }})", "SKIPPED"),
        _check("E2E ${{ matrix.os }} (giro ${{ matrix.giro }})", "SKIPPED")]


def _bash() -> str | None:
    if os.name != "nt":
        return shutil.which("bash")
    git_exe = shutil.which("git")  # Git Bash e non il bash di WSL, che non vede C:\
    found = [p / "bin" / "bash.exe" for p in Path(git_exe).resolve().parents] if git_exe else []
    return next((str(b) for b in found if b.exists()), None)


BASH = _bash()
pytestmark = pytest.mark.skipif(BASH is None, reason="bash non disponibile")


def _set(app: Path, rollup: list[dict], after: list[dict] | None = None, attempt: int = 1) -> None:
    bin_dir = app.parent / "bin"
    (bin_dir / "rollup.json").write_text(json.dumps({"statusCheckRollup": rollup}), encoding="utf-8")
    (bin_dir / "rollup2.json").write_text(json.dumps({"statusCheckRollup": after or []}), encoding="utf-8")
    (bin_dir / "attempt.txt").write_text(f"{attempt}\n", encoding="utf-8")
    (bin_dir / "log.txt").write_text(LOG, encoding="utf-8")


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
    _set(app, _rollup())
    return app


def _run(app: Path) -> str:
    who = {f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "Prova"),
                                                                            ("EMAIL", "prova@example.com"))}
    env = {**os.environ, **who, "PYTHON": Path(sys.executable).as_posix(),
           "PATH": f"{app.parent / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}"}
    out = subprocess.run([BASH or "", str(SCRIPT), "7"], cwd=app, env=env, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=120, check=False)
    return out.stdout + out.stderr


def _calls(app: Path) -> str:
    log = app.parent / "bin" / "calls.log"
    return log.read_text(encoding="utf-8") if log.exists() else ""


def test_clean_worktree_of_the_pr_branch_removed_wherever_it_is(app: Path) -> None:
    beside = app.parent / "app-tappa"  # accanto al repo, fuori da .claude/worktrees (come SearchJob-j2)
    git(app, "worktree", "add", "-q", str(beside), BRANCH)
    out = _run(app)
    assert "worktree rimossi 1" in out and "unita (8/8)" in out, out
    assert not beside.exists() and app.exists()
    assert BRANCH not in git(app, "branch", "--list")


def test_worktree_with_changes_is_left(app: Path) -> None:
    beside = app.parent / "app-tappa"
    git(app, "worktree", "add", "-q", str(beside), BRANCH)
    (beside / "tappa.txt").write_text("modifica non salvata\n", encoding="utf-8")
    out = _run(app)
    assert "ha modifiche, lasciato" in out and "worktree rimossi 0" in out, out
    assert (beside / "tappa.txt").read_text(encoding="utf-8") == "modifica non salvata\n"


def _pr_head(app: Path, name: str, text: str) -> None:
    """Il branch della PR con un file, pubblicato come `refs/pull/7/head` (come su GitHub)."""
    git(app, "checkout", "-q", BRANCH)
    (app / name).parent.mkdir(parents=True, exist_ok=True)
    commit(app, name, text, "Modifica della PR")
    git(app, "push", "-q", "origin", f"{BRANCH}:refs/pull/7/head")
    (app.parent / "bin" / "head.txt").write_text(git(app, "rev-parse", "HEAD") + "\n", encoding="utf-8")
    git(app, "checkout", "-q", "main")


def test_docs_only_pr_with_skipped_jobs_is_merged(app: Path) -> None:
    git(app, "checkout", "-q", BRANCH)
    git(app, "reset", "-q", "--hard", "main")  # la PR tocca solo i documenti
    git(app, "checkout", "-q", "main")
    _pr_head(app, "docs/perché.md", "nota\n")
    _set(app, DOCS)
    out = _run(app)
    assert "unita (solo documenti)" in out and "pr merge 7" in _calls(app), out


@pytest.mark.parametrize("head", [True, False])
def test_code_pr_with_skipped_jobs_is_not_merged(app: Path, head: bool) -> None:
    if head:
        _pr_head(app, "docs/nota.md", "nota\n")  # più tappa.txt: codice, anche se la CI ha saltato i job
    _set(app, DOCS)
    out = _run(app)
    assert "non unita" in out and "pr merge" not in _calls(app), out


def test_pending_check_is_not_merged(app: Path) -> None:
    _set(app, [*_rollup()[:-1], _check(HEAVY[-1], None, "IN_PROGRESS")])
    out = _run(app)
    assert "in corso" in out and "pr merge" not in _calls(app), out


def test_one_red_is_rerun_once_then_merged_and_annotated(app: Path) -> None:
    _set(app, _rollup(**{HEAVY[1]: "FAILURE"}), after=_rollup())
    out = _run(app)
    calls = _calls(app)
    assert "run rerun 4242 --failed" in calls and "pr merge 7" in calls, out
    assert calls.index("run rerun") < calls.index("run watch 4242") < calls.index("pr merge")
    assert "unita (8/8 dopo un rilancio)" in out and "da mettere nella stabilità" not in out, out
    text = git(app, "show", "origin/instabili:docs/ottimizzazione/instabili.md")
    assert f"| {FLAKY} |" in text and HEAVY[1] in text
    assert "pr create" in calls and git(app, "status", "--porcelain") == ""  # checkout pulito, main intatto
    assert "instabili" not in git(app, "show", "--stat", "main")


def test_flaky_test_seen_twice_is_flagged_but_merged(app: Path) -> None:
    git(app, "checkout", "-q", "main")
    (app / "docs" / "ottimizzazione").mkdir(parents=True)
    commit(app, "docs/ottimizzazione/instabili.md", f"| Test | Date | Controlli | Causa |\n|---|---|---|---|\n"
                                                    f"| {FLAKY} | 01/12/2026 | E2E |  |\n", "Instabili")
    git(app, "push", "-q", "origin", "main")
    _set(app, _rollup(**{HEAVY[0]: "FAILURE"}), after=_rollup())
    out = _run(app)
    assert f"da mettere nella stabilità: {FLAKY}" in out and "pr merge 7" in _calls(app), out
    assert "01/12/2026, " in git(app, "show", "origin/instabili:docs/ottimizzazione/instabili.md")


@pytest.mark.parametrize(("rollup", "attempt"), [
    (_rollup(**{HEAVY[0]: "FAILURE"}), 2),  # già rilanciato (anche da un giro precedente dello script)
    (_rollup(**{HEAVY[0]: "FAILURE", HEAVY[5]: "FAILURE"}), 1),  # due rossi
])
def test_no_rerun_when_already_rerun_or_more_reds(app: Path, rollup: list[dict], attempt: int) -> None:
    _set(app, rollup, after=_rollup(), attempt=attempt)
    out = _run(app)
    calls = _calls(app)
    assert "run rerun" not in calls and "pr merge" not in calls and "non unita" in out, out


def test_rerun_still_red_is_not_merged(app: Path) -> None:
    _set(app, _rollup(**{HEAVY[2]: "FAILURE"}), after=_rollup(**{HEAVY[2]: "FAILURE"}))
    out = _run(app)
    calls = _calls(app)
    assert calls.count("run rerun") == 1 and "pr merge" not in calls and "non unita" in out, out
    assert "instabili" not in git(app, "ls-remote", "origin")
