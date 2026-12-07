"""`.github/workflows/check.yml` (mini-tappa «Processo più veloce ed economico»): i job pesanti si saltano solo per le
PR di soli documenti, partono anche se il calcolo del tipo fallisce e nessun filtro di percorso lascia controlli in
attesa."""

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "check.yml"
FLOW = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
JOBS = FLOW["jobs"]


def test_heavy_jobs_skip_only_for_documents_and_fail_safe() -> None:
    for name in ("codice", "test", "e2e"):
        job = JOBS[name]
        assert job["needs"] == "tipo"
        cond = job["if"].replace(" ", "")
        # !cancelled(): con «tipo» fallito l'uscita è vuota e i job partono; senza, verrebbero saltati
        assert cond == "${{!cancelled()&&needs.tipo.outputs.solo_documenti!='true'}}", cond


def test_kind_and_documents_jobs_always_run() -> None:
    assert "if" not in JOBS["tipo"] and "if" not in JOBS["documenti"]
    assert JOBS["tipo"]["outputs"]["solo_documenti"] == "${{ steps.tipo.outputs.solo_documenti }}"
    step = next(s for s in JOBS["tipo"]["steps"] if s.get("id") == "tipo")["run"]
    assert "pull_request" in step and "|| echo codice" in step and "solo_documenti=" in step
    assert any("controlla_errori.py" in s.get("run", "") for s in JOBS["documenti"]["steps"])


def test_documents_job_runs_the_tests_that_read_documents() -> None:
    # con i job pesanti saltati, solo questo job vede una PR che rompe lezioni, regia o hook (#127)
    # comandi interi: nessuna opzione (--ignore, --deselect, -m, --co) o coda («|| :») può passare
    job = JOBS["documenti"]
    assert [s["run"] for s in job["steps"] if "run" in s] == [
        "python3 -I scripts/controlla_errori.py",
        "python3 -I scripts/controlla_mappa.py",  # solo avviso: esce 0
        "cd backend && uv run pytest -q tests/scripts tests/test_error_rules_repo.py",
    ]
    for part in (job, *job["steps"]):
        assert "if" not in part and "continue-on-error" not in part


def test_no_path_filters_on_triggers() -> None:
    triggers = FLOW[True]  # «on» letto da YAML 1.1 come True
    assert not any("paths" in k for t in triggers.values() if isinstance(t, dict) for k in t)
    assert set(triggers) == {"pull_request", "push", "workflow_dispatch"}
