"""`.github/workflows/check.yml` (mini-tappa «Processo più veloce ed economico»): i job pesanti si saltano solo per le
PR di soli documenti, partono anche se il calcolo del tipo fallisce e nessun filtro di percorso lascia controlli in
attesa."""

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "check.yml"
FLOW = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
JOBS = FLOW["jobs"]


def test_heavy_jobs_skip_only_for_documents_and_fail_safe() -> None:
    for name in ("codice", "test", "e2e", "codice-win", "test-win", "e2e-win"):
        job = JOBS[name]
        assert {"tipo", "giri"} <= set(job["needs"])
        cond = job["if"].replace(" ", "")
        # !cancelled(): con «tipo» fallito l'uscita è vuota e i job partono; senza, verrebbero saltati
        assert cond.startswith("${{!cancelled()&&needs.tipo.outputs.solo_documenti!='true'"), cond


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
    assert set(triggers) == {"pull_request", "push", "schedule", "workflow_dispatch"}


def test_giri_job_decides_rounds_and_systems_and_fails_safe() -> None:
    """Bozza: 1 giro solo su Linux; pronta: 3 su entrambi; 1 giro solo se lo dice `controlli_pr.py giri` (calcolato,
    mai un'etichetta). Con l'uscita vuota i job pesanti ricadono su 3 giri e due sistemi."""
    job = JOBS["giri"]
    run = next(s for s in job["steps"] if s.get("id") == "giri")["run"]
    assert "scripts/controlli_pr.py giri origin/main" in run and "|| echo 3" in run
    assert "windows=no" in run and "BOZZA" in run
    assert "ref" in job["steps"][0]["with"] and job["steps"][0]["with"]["fetch-depth"] == 0
    for name in ("codice", "test", "e2e"):
        assert JOBS[name]["strategy"]["matrix"]["os"] == ["ubuntu-latest"]
    for name in ("codice-win", "test-win", "e2e-win"):  # uscita vuota (fail-safe): `!= 'no'` fa partire Windows
        assert JOBS[name]["strategy"]["matrix"]["os"] == ["windows-latest"]
        assert "needs.giri.outputs.windows != 'no'" in JOBS[name]["if"]
    title = JOBS["e2e"]["name"]
    assert "needs.giri.outputs.etichetta || '3 giri'" in title
    assert "needs.giri.outputs.giri || 3" in next(s for s in JOBS["e2e"]["steps"] if s.get("name") == "E2E isolati")["run"]
