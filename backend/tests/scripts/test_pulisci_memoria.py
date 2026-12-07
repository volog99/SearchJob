"""`scripts/pulisci-memoria.ps1 -Prova`: elenca senza chiudere e non nomina mai claude.exe (solo Windows)."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[3] / "scripts" / "pulisci-memoria.ps1"
pytestmark = pytest.mark.skipif(os.name != "nt", reason="PowerShell 5.1 di Windows")


def _run(*args: str) -> str:
    ps = shutil.which("powershell") or "powershell"
    r = subprocess.run(
        [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT), *args],
        capture_output=True, text=True, timeout=120,
    )
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_prova_non_elenca_claude_e_stampa_la_memoria():
    out = _run("-Prova")
    assert re.search(r"libera prima=\d+MB dopo=\d+MB chiusi=\d+ \(prova\)", out)
    assert "claude.exe" not in out.lower()
    for riga in out.splitlines():
        if riga.startswith("PROVA "):
            assert re.search(r"(tail|bash|cmd|gh|sleep|node)\.exe|wsl --shutdown", riga.lower())


def test_prova_non_scrive_il_log():
    log = Path(os.environ["LOCALAPPDATA"]) / "SearchJob" / "memoria.log"
    prima = log.read_bytes() if log.exists() else None
    _run("-Prova")
    assert (log.read_bytes() if log.exists() else None) == prima
