"""Nessun file del repo contiene marcatori di conflitto rimasti da un'unione (errori-r10-azcv: il merge c9bb71da li
ha committati nel client generato). Gira in CI su ogni PR: un'unione committata a metà non arriva a `main`."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
# Costruito a pezzi: il file stesso non deve contenere un marcatore a inizio riga
MARKER = "^(" + "<" * 7 + "|" + ">" * 7 + ")( |$)"


def test_no_conflict_markers_in_tracked_files() -> None:
    out = subprocess.run(["git", "grep", "-nE", MARKER], cwd=ROOT, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=60, check=False)
    assert out.returncode in (0, 1), out.stderr  # 1 = nessuna riga trovata; 2+ = git non funziona
    assert out.stdout == "", "Marcatori di conflitto rimasti dall'unione:\n" + out.stdout[:2000]


def test_the_pattern_finds_a_real_marker() -> None:
    """Il falso negativo: lo schema trova un marcatore vero e non una riga che lo cita a metà."""
    pattern = re.compile(MARKER, re.M)
    assert pattern.search("x\n" + "<" * 7 + " HEAD\ny\n")
    assert pattern.search(">" * 7 + " origin/main")
    assert not pattern.search("block = re.compile(r\"" + "<" * 7 + " [^\\n]*\")")
