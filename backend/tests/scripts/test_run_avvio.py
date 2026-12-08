"""Run di «Verifica» falliti all'avvio (`startup_failure`, 0 lavori) o mai partiti: `attendi-ci.sh` e `pr-stato.sh`
con un `gh` finto escono con un codice dedicato (3 e 4), non con un verde, un rosso o un'attesa infinita
(07/12/2026, PR #244: 3 ore perse)."""

import os
import subprocess
from pathlib import Path

import pytest

from .test_attendi_ci import BASH

SCRIPTS = Path(__file__).parents[3] / "scripts"
pytestmark = pytest.mark.skipif(BASH is None, reason="bash non disponibile")
GH = """#!/usr/bin/env bash
d="$(cd "$(dirname "$0")" && pwd)"
case "$*" in
  *headRefOid*"-q"*) echo abc123 ;;
  "pr view"*) echo "PR finta" ;;
  "run list"*"--workflow"*) cat "$d/run.txt" ;;
  "run list"*) cat "$d/esiste.txt" ;;
  "run view"*) cat "$d/jobs.txt" ;;
  *"--watch"*) exit 0 ;;
  "pr checks"*"select"*) grep -c -v -e '^pass$' -e '^skipping$' "$d/checks.txt" || true ;;
  "pr checks"*) wc -l < "$d/checks.txt" | tr -d ' ' ;;
esac
"""


def _run(tmp_path: Path, script: str, *, run: str, jobs: str = "2", esiste: str = "1",
         checks: tuple[str, ...] = ("pass",)) -> subprocess.CompletedProcess[str]:
    files = {"gh": GH, "run.txt": run, "jobs.txt": jobs, "esiste.txt": esiste,
             "checks.txt": "".join(f"{c}\n" for c in checks)}
    for name, text in files.items():
        suffix = "\n" if name in ("run.txt", "jobs.txt", "esiste.txt") and text else ""
        (tmp_path / name).write_text(text + suffix, encoding="utf-8", newline="\n")
    (tmp_path / "gh").chmod(0o755)
    env = {**os.environ, "ATTESA_GIRI": "2", "ATTESA_PAUSA": "0",
           "PATH": f"{tmp_path}{os.pathsep}{os.environ.get('PATH', '')}"}
    return subprocess.run([BASH or "", str(SCRIPTS / script), "7"], env=env, capture_output=True, text=True,
                          timeout=60, check=False)


@pytest.mark.parametrize("script", ["attendi-ci.sh", "pr-stato.sh"])
def test_startup_failure_exits_3_with_rerun_hint(tmp_path: Path, script: str) -> None:
    out = _run(tmp_path, script, run="99|startup_failure|completed", jobs="0")
    assert out.returncode == 3
    assert "Run fallito all'avvio: rilancia con gh run rerun 99" in out.stdout


@pytest.mark.parametrize("script", ["attendi-ci.sh", "pr-stato.sh"])
def test_completed_run_with_zero_jobs_exits_3(tmp_path: Path, script: str) -> None:
    out = _run(tmp_path, script, run="42|failure|completed", jobs="0")
    assert out.returncode == 3
    assert "gh run rerun 42" in out.stdout


def test_no_run_exits_4_with_rerun_suggestion(tmp_path: Path) -> None:
    out = _run(tmp_path, "attendi-ci.sh", run="", esiste="")
    assert out.returncode == 4
    assert "rilancia la CI" in out.stderr


def test_normal_run_unchanged(tmp_path: Path) -> None:
    ok = _run(tmp_path, "attendi-ci.sh", run="5|success|completed", jobs="3")
    assert ok.returncode == 0
    red = _run(tmp_path, "attendi-ci.sh", run="5|failure|completed", jobs="3", checks=("pass", "fail"))
    assert red.returncode == 1
    stato = _run(tmp_path, "pr-stato.sh", run="5||in_progress", jobs="0")
    assert stato.returncode == 0  # in corso con 0 lavori: non è ancora un avvio fallito
