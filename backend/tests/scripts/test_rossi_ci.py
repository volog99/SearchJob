"""`scripts/rossi-ci.sh` su log finti (nessuna rete): solo i test rossi, al massimo 40 righe."""

import subprocess
from pathlib import Path

import pytest

from tests.scripts.test_attendi_ci import BASH

SCRIPT = Path(__file__).parents[3] / "scripts" / "rossi-ci.sh"
pytestmark = pytest.mark.skipif(BASH is None, reason="bash non disponibile")

PYTEST_LOG = (
    "backend\tRun\t2026-12-07T10:00:00.1Z ============ FAILURES ============\n"
    "backend\tRun\t2026-12-07T10:00:00.2Z tests/jobs/test_a.py:42: AssertionError\n"
    "backend\tRun\t2026-12-07T10:00:00.3Z FAILED tests/jobs/test_a.py::test_uno - assert 1 == 2\n"
    "backend\tRun\t2026-12-07T10:00:00.4Z FAILED tests/jobs/test_b.py::test_due[x] - KeyError: 'k'\n"
    "backend\tRun\t2026-12-07T10:00:00.5Z 2 failed, 300 passed in 10s\n"
)
PLAYWRIGHT_LOG = (
    "  1) e2e/home.spec.ts:12:5 › home mostra il titolo\n\n"
    "    Error: expect(locator).toBeVisible()\n"
    "    Timeout 5000ms\n"
    "  1 failed\n"
)


def _run(testo: str) -> list[str]:
    r = subprocess.run([BASH, str(SCRIPT), "-"], input=testo, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    return r.stdout.splitlines()


def test_pytest_rossi_con_file_riga_e_messaggio():
    assert _run(PYTEST_LOG) == [
        "tests/jobs/test_a.py::test_uno | tests/jobs/test_a.py:42 | assert 1 == 2",
        "tests/jobs/test_b.py::test_due[x] | tests/jobs/test_b.py | KeyError: 'k'",
    ]


def test_playwright_rosso():
    righe = _run(PLAYWRIGHT_LOG)
    assert len(righe) == 1
    assert "home.spec.ts:12" in righe[0] and "toBeVisible" in righe[0]


def test_massimo_40_righe_e_log_pulito():
    molti = "".join(f"FAILED tests/x.py::test_{i} - boom\n" for i in range(60))
    righe = _run(molti)
    assert len(righe) == 41 and righe[-1] == "... altri 20 test rossi"
    assert "Nessun test rosso" in _run("tutto ok\n")[0]
