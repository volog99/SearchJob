"""`.github/workflows/check.yml`, ordine e carico dei job (tappa «CI più leggera», decisioni del capo del 07/12/2026):
Windows solo dopo il verde di Linux, cancello economico, main solo Linux, mutazioni solo Linux e non in bozza,
notte con tutta la matrice."""

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "check.yml"
FLOW = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
JOBS = FLOW["jobs"]
LINUX = ("codice", "test", "e2e")
WIN = ("codice-win", "test-win", "e2e-win")


def _run(job: str, step_name: str) -> str:
    return next(s for s in JOBS[job]["steps"] if s.get("name", "").startswith(step_name))["run"]


def test_windows_jobs_wait_for_all_green_linux_jobs() -> None:
    for name in WIN:
        job = JOBS[name]
        assert job["strategy"]["matrix"]["os"] == ["windows-latest"]
        assert set(LINUX) <= set(job["needs"])
        cond = job["if"]
        for linux in LINUX:
            assert f"needs.{linux}.result == 'success'" in cond
        assert "needs.giri.outputs.windows != 'no'" in cond and "!cancelled()" in cond
        assert "solo_documenti != 'true'" in cond


def test_linux_heavy_jobs_wait_for_the_cheap_gate() -> None:
    for name in ("test", "e2e"):
        assert "codice" in JOBS[name]["needs"]
        assert "needs.codice.result == 'success'" in JOBS[name]["if"]
    assert JOBS["codice"]["needs"] == ["tipo", "giri"]  # il cancello non aspetta nessun job pesante
    for name in ("codice", "test", "e2e"):
        assert JOBS[name]["strategy"]["matrix"]["os"] == ["ubuntu-latest"]


def test_check_names_are_unchanged_for_the_merge_gate() -> None:
    assert JOBS["codice"]["name"] == JOBS["codice-win"]["name"]
    assert JOBS["test"]["name"] == JOBS["test-win"]["name"]
    assert "etichetta_win" in JOBS["e2e-win"]["name"] and "etichetta ||" in JOBS["e2e"]["name"]
    assert "giri_win" in next(s for s in JOBS["e2e-win"]["steps"] if s.get("name") == "E2E isolati")["run"]


def test_mutations_only_on_linux_and_not_in_drafts() -> None:
    assert not any("mutazioni.py" in s.get("run", "") for s in JOBS["test-win"]["steps"])
    step = next(s for s in JOBS["test"]["steps"] if "mutazioni.py" in s.get("run", ""))
    assert step["if"].replace(" ", "") == "${{needs.giri.outputs.mutazioni!='no'}}"
    run = _run("giri", "Quanti giri")
    assert 'mutazioni=no' in run and run.index("BOZZA") < run.index("mutazioni=no")


def test_giri_job_rules_per_event() -> None:
    run = _run("giri", "Quanti giri")
    assert 'giri_win=1; etichetta_win="1 giro"' in run  # PR pronta: Windows a 1 giro
    assert 'giri=3; etichetta="3 giri"; giri_win=3' in run  # notte, a mano e fail-safe: 3 giri ovunque
    push = run[run.index('elif [ "$EVENTO" = push ]'):]
    assert "giri=1" in push and "windows=no" in push  # push su main: solo Linux, 1 giro
    draft = run[run.index('if [ "$BOZZA" = true ]'):run.index("elif [ \"$(python3")]
    assert "windows=no" in draft and "giri=1" in draft


def test_nightly_schedule_runs_the_full_matrix_on_main() -> None:
    triggers = FLOW[True]
    cron = triggers["schedule"][0]["cron"]
    assert cron.split()[:2] == ["17", "3"]  # verso le 03:17
    run = _run("giri", "Quanti giri")
    assert 'EVENTO" = pull_request' in run and 'EVENTO" = push' in run  # schedule non è né l'uno né l'altro


def test_windows_check_skips_what_linux_already_checks() -> None:
    script = (WORKFLOW.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "SOLO_WINDOWS" in script
    # mypy resta su Windows: i rami win32 (lock.py con msvcrt, keyguard.py con DPAPI) li controlla solo lì
    mypy = next(line for line in script.splitlines() if "scripts/mypy.sh" in line and not line.lstrip().startswith("#"))
    assert mypy.startswith("scripts/mypy.sh") and "SOLO_WINDOWS" not in mypy
    prima = script[:script.index(mypy)].splitlines()  # nessun blocco `if SOLO_WINDOWS` ancora aperto
    aperti = sum(1 for r in prima if r.startswith("if ") and not r.endswith("fi")) - sum(1 for r in prima if r == "fi")
    assert aperti == 0
    # concurrency: la notturna ha un gruppo suo
    group = FLOW["concurrency"]["group"]
    assert "'schedule'" in group and "'notte'" in group and group.startswith("verifica-${{ github.ref }}")
    assert FLOW["concurrency"]["cancel-in-progress"] is True
    for cmd in ("ruff check", "e2e-schemi.sh", "colori.mjs", "contrasti.mjs", "controlla_errori.py",
                "bun run lint", "bun run typecheck"):
        line = next(line for line in script.splitlines() if cmd in line and not line.lstrip().startswith("#"))
        before = script[:script.index(line)]
        guard = before.rfind('SOLO_WINDOWS'), before.rfind("\nfi")
        assert line.lstrip().startswith("[ -n") and "SOLO_WINDOWS" in line or guard[0] > guard[1], cmd
    assert "bun run test:unit" in script and "bun run build" in script
    step = _run("codice-win", "check.sh")
    assert "SOLO_WINDOWS=${{ runner.os == 'Windows' && '1' || '' }}" in step
