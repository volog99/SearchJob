"""`scripts/attendi-ci.sh` con un `gh` finto (nessuna rete): l'uscita è 0 solo con i controlli verdi. `gh pr checks
--watch` esce con 0 anche a controlli rossi (visto sulla PR #154): chi si fida del codice d'uscita univa un rosso."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[3] / "scripts" / "attendi-ci.sh"
GH = """#!/usr/bin/env bash
d="$(cd "$(dirname "$0")" && pwd)"
case "$*" in
  *headRefOid*) echo abc123 ;;
  "run list"*) echo 1 ;;
  *"--watch"*) exit 0 ;;  # come il gh visto in CI: finito, ma esce con 0 anche con un controllo rosso
  "pr checks"*"select"*) grep -c -v -e '^pass$' -e '^skipping$' "$d/checks.txt" || true ;;  # il --jq del vero gh
  "pr checks"*) wc -l < "$d/checks.txt" | tr -d ' ' ;;
esac
"""


def _bash() -> str | None:
    if os.name != "nt":
        return shutil.which("bash")
    git_exe = shutil.which("git")  # Git Bash e non il bash di WSL
    found = [p / "bin" / "bash.exe" for p in Path(git_exe).resolve().parents] if git_exe else []
    return next((str(b) for b in found if b.exists()), None)


BASH = _bash()
pytestmark = pytest.mark.skipif(BASH is None, reason="bash non disponibile")


def _exit(tmp_path: Path, buckets: list[str]) -> int:
    (tmp_path / "gh").write_text(GH, encoding="utf-8", newline="\n")
    (tmp_path / "gh").chmod(0o755)
    (tmp_path / "checks.txt").write_text("".join(f"{b}\n" for b in buckets), encoding="utf-8", newline="\n")
    env = {**os.environ, "ATTESA_GIRI": "2", "ATTESA_PAUSA": "0", "PATH": f"{tmp_path}{os.pathsep}{os.environ.get('PATH', '')}"}
    out = subprocess.run([BASH or "", str(SCRIPT), "7"], env=env, capture_output=True, text=True, timeout=60,
                         check=False)
    return out.returncode


def test_all_green_exits_zero(tmp_path: Path) -> None:
    assert _exit(tmp_path, ["pass", "pass", "skipping"]) == 0


@pytest.mark.parametrize("buckets", [["pass", "fail"], ["cancel", "pass"], ["fail", "cancel"]])
def test_a_red_or_cancelled_check_never_exits_zero(tmp_path: Path, buckets: list[str]) -> None:
    assert _exit(tmp_path, buckets) != 0


def test_no_checks_never_exits_zero(tmp_path: Path) -> None:
    assert _exit(tmp_path, []) != 0
