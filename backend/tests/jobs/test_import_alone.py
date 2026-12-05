"""Ogni lettore di `jobs/` si importa da solo in un processo nuovo (errore 636: import circolare visto solo dagli
script, perché l'app e i test caricano prima il registro delle fonti)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).parents[2]


@pytest.mark.parametrize("module", ["render", "endpoint_probe", "json_jobs", "domains", "embedded_json", "rawdata",
                                    "dedup", "webpolicy", "sources.public_endpoint", "sources.ats.detect"])
def test_module_imports_alone(module: str, tmp_path: Path) -> None:
    # niente .pyc nel repo e nessuna cartella dati vera (il database è già quello temporaneo di conftest)
    env = os.environ | {"PYTHONDONTWRITEBYTECODE": "1", "SEARCHJOB_DATA_DIR": str(tmp_path)}
    done = subprocess.run([sys.executable, "-c", f"import searchjob.jobs.{module}"], cwd=BACKEND, env=env,
                          capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stderr[-2000:]
