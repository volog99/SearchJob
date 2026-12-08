"""`scripts/unisci-tappa.sh` eseguito davvero su un clone git finto, con un `gh` finto (nessuna rete): dopo l'unione
toglie il worktree pulito del branch della PR ovunque sia (errore J2-8), mai uno con modifiche né il checkout
principale. Unisce le PR di soli documenti con i job pesanti saltati, mai una PR di codice; un solo controllo rosso
si rilancia una volta e, se torna verde, il test finisce in `docs/ottimizzazione/instabili.md` con una PR a parte."""

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.updates.gitrepo import IDENTITY, commit, git, make_repos, publish

SCRIPT = Path(__file__).parents[3] / "scripts" / "unisci-tappa.sh"
BRANCH = "tappa-finta"
GH = f"""#!/usr/bin/env bash
d="$(cd "$(dirname "$0")" && pwd)"
printf '%s\\n' "$*" >> "$d/calls.log"
case "$*" in *$'\\r'*) echo "HTTP 404: Not Found" >&2; exit 1 ;; esac  # come il gh vero
case "$*" in
  *"--jq .state"*) echo OPEN ;;
  "api "*check-runs*) cat "$d/checkruns.json" 2>/dev/null || echo '[]' ;;
  *"--json statusCheckRollup"*) [ -f "$d/ghfail" ] && exit 1; if [ -f "$d/rerun" ]; then cat "$d/rollup2.json"; else cat "$d/rollup.json"; fi ;;
  *headRefName*) echo {BRANCH} ;;
  *headRefOid*) cat "$d/head.txt" 2>/dev/null ;;
  "run view "*"--log-failed"*) cat "$d/log.txt" ;;
  "run view "*"--json jobs"*) cat "$d/jobs.txt" ;;
  "run view "*attempt*) if [ -f "$d/rerun" ]; then echo 2; else cat "$d/attempt.txt"; fi ;;
  "run rerun "*) [ -f "$d/norerun" ] || touch "$d/rerun" ;;
  "pr list "*) cat "$d/aperte.txt" 2>/dev/null || echo 0 ;;
  *) exit 0 ;;
esac
"""
RUN = "https://github.com/o/r/actions/runs/{}/job/1"
SISTEMI = ("ubuntu-latest", "windows-latest")
HEAVY = ([f"Backend, tipi, lint e build ({os})" for os in SISTEMI]
         + [f"Backend, test e mutazioni ({os}, parte {p}/3)" for os in SISTEMI for p in (1, 2, 3)]
         + [f"E2E {os} (parte {p}/3, 3 giri)" for os in SISTEMI for p in (1, 2, 3)])
FLAKY = "tests/catalog/test_x.py::test_a"
LOG = f"Backend (windows-latest)\tcheck.sh\t2026-12-05T09:07:19Z FAILED {FLAKY} - AssertionError: x\n"


def _check(name: str, conclusion: str | None = "SUCCESS", status: str = "COMPLETED") -> dict:
    return {"__typename": "CheckRun", "name": name, "status": status, "conclusion": conclusion,
            "detailsUrl": RUN.format(4242)}


def _rollup(**changed: str) -> list[dict]:
    return [_check(n, changed.get(n, "SUCCESS")) for n in ["Tipo di modifica", "Documenti", *HEAVY]]


DOCS = [_check("Tipo di modifica"), _check("Documenti"),
        _check("Backend, tipi, lint e build (${{ matrix.os }})", "SKIPPED"),
        _check("Backend, test e mutazioni (${{ matrix.os }}, parte ${{ matrix.parte }}/3)", "SKIPPED"),
        _check("E2E ${{ matrix.os }} (parte ${{ matrix.parte }}/3, ${{ github.event.pull_request.draft == true && '1 giro' || '3 giri' }})", "SKIPPED")]


def _bash() -> str | None:
    if os.name != "nt":
        return shutil.which("bash")
    git_exe = shutil.which("git")  # Git Bash e non il bash di WSL, che non vede C:\
    found = [p / "bin" / "bash.exe" for p in Path(git_exe).resolve().parents] if git_exe else []
    return next((str(b) for b in found if b.exists()), None)


BASH = _bash()
pytestmark = pytest.mark.skipif(BASH is None, reason="bash non disponibile")


def _set(app: Path, rollup: list[dict], after: list[dict] | None = None, attempt: int = 1,
         failed: str = HEAVY[1]) -> None:
    bin_dir = app.parent / "bin"
    (bin_dir / "jobs.txt").write_text(f"{failed}\n", encoding="utf-8")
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
    git(app, "push", "-q", "origin", f"+{BRANCH}:refs/pull/7/head")
    (bin_dir / "head.txt").write_text(git(app, "rev-parse", BRANCH) + "\n", encoding="utf-8")
    return app


def _run(app: Path, cwd: Path | None = None, **extra: str) -> str:
    # `controlli_pr.py` chiama gh con subprocess: su Windows un gh senza estensione non parte, quindi lo si dà via bash
    extra = {"CONTROLLI_PR_GH": shlex.join([BASH or "", str(app.parent / "bin" / "gh")]), **extra}
    who = {f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "Prova"),
                                                                            ("EMAIL", "prova@example.com"))}
    env = {**os.environ, **who, "PYTHON": Path(sys.executable).as_posix(), **extra,
           "PATH": f"{app.parent / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}"}
    out = subprocess.run([BASH or "", str(SCRIPT), "7"], cwd=cwd or app, env=env, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=120, check=False)
    return f"{out.stdout}{out.stderr}[uscita {out.returncode}]"


def _calls(app: Path) -> str:
    log = app.parent / "bin" / "calls.log"
    return log.read_text(encoding="utf-8") if log.exists() else ""


def test_clean_worktree_of_the_pr_branch_removed_wherever_it_is(app: Path) -> None:
    beside = app.parent / "app-tappa"  # accanto al repo, fuori da .claude/worktrees (come SearchJob-j2)
    git(app, "worktree", "add", "-q", str(beside), BRANCH)
    out = _run(app)
    assert "worktree rimossi 1" in out and "unita (14/14)" in out, out
    sha = (app.parent / "bin" / "head.txt").read_text(encoding="utf-8").strip()
    assert f"pr merge 7 --squash --match-head-commit {sha}\n" in _calls(app)  # niente commit arrivati dopo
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
    git(app, "push", "-q", "origin", f"+{BRANCH}:refs/pull/7/head")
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
    assert "unita (14/14 dopo un rilancio)" in out and "da mettere nella stabilità" not in out, out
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


def test_head_different_from_the_checked_one_is_code(app: Path) -> None:
    git(app, "checkout", "-q", BRANCH)
    git(app, "reset", "-q", "--hard", "main")
    git(app, "checkout", "-q", "main")
    _pr_head(app, "docs/nota.md", "nota\n")  # PR di soli documenti...
    (app.parent / "bin" / "head.txt").write_text(git(app, "rev-parse", "main") + "\n", encoding="utf-8")
    _set(app, DOCS)  # ...ma GitHub dice un'altra head: il tipo non si può calcolare, quindi «codice»
    out = _run(app)
    assert "non unita" in out and "pr merge" not in _calls(app), out


def test_rerun_not_started_stops_and_next_run_still_annotates(app: Path) -> None:
    _set(app, _rollup(**{HEAVY[1]: "FAILURE"}), after=_rollup())
    (app.parent / "bin" / "norerun").write_text("", encoding="utf-8")
    out = _run(app, UNISCI_ATTESA="1")
    assert "rilancio del run 4242 non ancora partito" in out and "pr merge" not in _calls(app), out
    (app.parent / "bin" / "rerun").write_text("", encoding="utf-8")  # il rilancio parte e finisce verde
    out = _run(app)
    calls = _calls(app)
    assert calls.count("run rerun") == 1 and "pr merge 7" in calls and "dopo un rilancio" in out, out
    assert f"| {FLAKY} |" in git(app, "show", "origin/instabili:docs/ottimizzazione/instabili.md")


@pytest.mark.parametrize("open_pr", [True, False])
def test_instabili_branch_is_the_base_only_with_an_open_pr(app: Path, open_pr: bool) -> None:
    git(app, "checkout", "-q", "-b", "instabili")
    (app / "docs" / "ottimizzazione").mkdir(parents=True)
    commit(app, "docs/ottimizzazione/instabili.md", "| Test | Date | Controlli | Causa |\n|---|---|---|---|\n"
                                                    "| tests/vecchio.py::test_v | 01/12/2026 | E2E |  |\n", "Vecchio")
    git(app, "push", "-q", "origin", "instabili")
    git(app, "checkout", "-q", "main")
    git(app, "branch", "-q", "-D", "instabili")
    (app.parent / "bin" / "aperte.txt").write_text("1\n" if open_pr else "0\n", encoding="utf-8")
    _set(app, _rollup(**{HEAVY[1]: "FAILURE"}), after=_rollup())
    out = _run(app)
    git(app, "fetch", "-q", "origin", "+refs/heads/instabili:refs/remotes/origin/instabili")
    text = git(app, "show", "origin/instabili:docs/ottimizzazione/instabili.md")
    assert f"| {FLAKY} |" in text, out
    assert ("tests/vecchio.py" in text) is open_pr  # un resto senza PR aperta non è la base
    assert ("pr create" in _calls(app)) is not open_pr


# --- E2E «1 giro, aggiornamento pulito»: unisci-tappa.sh rifà il calcolo di `controlli_pr.py giri` ----------------

FAST = "1 giro, aggiornamento pulito"
E2E = [n for n in HEAVY if n.startswith("E2E ")]


def _fast_rollup() -> list[dict]:
    return [_check(n.replace("3 giri", FAST)) for n in ["Tipo di modifica", "Documenti", *HEAVY]]


def _clean_update(app: Path) -> None:
    """La head della PR è l'unione di git di main nel branch (nessun conflitto); il genitore ha i 3 giri verdi."""
    git(app, "checkout", "-q", "main")
    commit(app, "novita.txt", "su main\n", "Novita su main")
    git(app, "push", "-q", "origin", "main")
    git(app, "checkout", "-q", BRANCH)
    git(app, "merge", "-q", "--no-ff", "-m", "Unione di main", "main")
    git(app, "push", "-q", "origin", f"+{BRANCH}:refs/pull/7/head")
    (app.parent / "bin" / "head.txt").write_text(git(app, "rev-parse", "HEAD") + "\n", encoding="utf-8")
    git(app, "checkout", "-q", "main")
    runs = [{"name": n, "conclusion": "success"} for n in E2E]
    (app.parent / "bin" / "checkruns.json").write_text(json.dumps(runs), encoding="utf-8")


def test_fast_e2e_with_a_head_that_is_not_a_clean_update_is_not_merged(app: Path) -> None:
    _set(app, _fast_rollup())  # nomi «aggiornamento pulito», ma la head è un commit qualunque: giri dà 3
    out = _run(app)
    assert "non è un'unione pulita" in out and "non unita" in out and "pr merge" not in _calls(app), out


def test_fast_e2e_after_a_clean_update_with_green_full_run_is_merged(app: Path) -> None:
    _clean_update(app)
    _set(app, _fast_rollup())
    out = _run(app)
    assert "unita (14/14)" in out and "pr merge 7" in _calls(app), out


def test_unreadable_checks_are_not_merged(app: Path) -> None:
    _clean_update(app)
    _set(app, _fast_rollup())
    (app.parent / "bin" / "ghfail").write_text("", encoding="utf-8")  # gh pr view fallisce: niente unione a occhi chiusi
    out = _run(app)
    assert "non unita" in out and "pr merge" not in _calls(app), out



# --- E2E Windows a 1 giro, Linux a 3 (decisione del capo, 07/12/2026) -------------------------------------------------

def _linux_three_windows_one() -> list[dict]:
    return [_check(n.replace("3 giri", "1 giro") if "windows" in n else n) for n in ["Tipo di modifica", "Documenti", *HEAVY]]


def test_windows_one_round_with_linux_three_rounds_is_merged(app: Path) -> None:
    _set(app, _linux_three_windows_one())
    out = _run(app)
    assert "unita (14/14)" in out and "pr merge 7" in _calls(app), out


def test_linux_one_round_is_not_merged(app: Path) -> None:
    rollup = [_check(n.replace("3 giri", "1 giro") if n == E2E[0] else n) for n in ["Tipo di modifica", "Documenti", *HEAVY]]
    _set(app, rollup)
    out = _run(app)
    assert "non unita" in out and "pr merge" not in _calls(app), out

def _publish_behind(app: Path, *titles: str) -> None:
    """main di GitHub avanza di commit che il clone non ha ancora (un'altra regia ha unito nel frattempo)."""
    other = app.parent / "altra-regia"
    subprocess.run(["git", *IDENTITY, "clone", "-q", str(app.parent / "origin.git"), str(other)], check=True,
                   capture_output=True)
    publish(other, *titles)


def test_main_of_the_main_worktree_is_updated_even_when_run_from_another_worktree(app: Path) -> None:
    """Errore: il pull finale girava nella cartella e sul branch di chi lanciava lo script, non in main."""
    _publish_behind(app, "Altra uno", "Altra due")
    elsewhere = app.parent / "app-altro"
    git(app, "worktree", "add", "-q", "-b", "altro", str(elsewhere), "main")
    out = _run(app, cwd=elsewhere)
    assert "unita (14/14)" in out and "fallito" not in out and out.endswith("[uscita 0]"), out
    assert git(app, "rev-parse", "main") == git(app.parent / "origin.git", "rev-parse", "main")
    assert git(app, "log", "-2", "--format=%s", "main").splitlines() == ["Altra due", "Altra uno"]
    assert git(elsewhere, "rev-parse", "--abbrev-ref", "HEAD") == "altro"  # il branch di chi lancia non si tocca


def test_main_two_commits_behind_is_updated_and_exit_ok(app: Path) -> None:
    _publish_behind(app, "Altra uno", "Altra due")
    assert git(app, "rev-parse", "main") != git(app.parent / "origin.git", "rev-parse", "main")
    out = _run(app)
    assert "unita (14/14)" in out and out.endswith("[uscita 0]"), out
    assert git(app, "rev-parse", "main") == git(app.parent / "origin.git", "rev-parse", "main")


def test_main_with_own_commits_is_kept_with_a_clear_message(app: Path) -> None:
    mine = commit(app, "mio.txt", "mio\n", "Commit solo locale")
    _publish_behind(app, "Altra uno")
    out = _run(app)
    assert "main locale ha commit propri" in out and out.endswith("[uscita 0]"), out
    assert git(app, "rev-parse", "main") == mine  # niente perso

