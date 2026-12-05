"""Ogni lettore di `jobs/` si importa da solo in un processo nuovo (errore 636: import circolare visto solo dagli
script, perché l'app e i test caricano prima il registro delle fonti)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).parents[2]


@pytest.mark.parametrize("module", ["render", "endpoint_probe", "json_jobs", "embedded_json", "rawdata", "dedup",
                                    "webpolicy", "sources.public_endpoint"])
def test_module_imports_alone(module: str) -> None:
    done = subprocess.run([sys.executable, "-c", f"import searchjob.jobs.{module}"], cwd=BACKEND, env=os.environ.copy(),
                          capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stderr[-2000:]
