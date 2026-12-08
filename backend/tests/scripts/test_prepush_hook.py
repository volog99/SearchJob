"""`.githooks/pre-push` e `scripts/installa-hook.sh` eseguiti con bash vero su un clone git finto (nessuna rete)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.updates.gitrepo import commit, git, make_repos

ROOT = Path(__file__).parents[3]
RIGA_OK = "| 1 | Errore di prova | Banale | Processo | Regola di prova [scritta: prova] |\n"
INTESTAZIONE = "| # | Errore | Gravità | Fase/Task | Regola applicata |\n|---|---|---|---|---|\n"


def _bash() -> str | None:
    if os.name != "nt":
        return shutil.which("bash")
    git_exe = shutil.which("git")
    found = [p / "bin" / "bash.exe" for p in Path(git_exe).resolve().parents] if git_exe else []
    return next((str(b) for b in found if b.exists()), None)


BASH = _bash()
pytestmark = pytest.mark.skipif(BASH is None, reason="bash non disponibile")


@pytest.fixture
def app(tmp_path: Path) -> Path:
    """Clone finto con gli script veri, un registro valido e una mappa minima, già pubblicati su `origin/main`."""
    clone, _ = make_repos(tmp_path)
    shutil.copytree(ROOT / "scripts", clone / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / ".githooks", clone / ".githooks")
    cartella = clone / "docs" / "ottimizzazione"
    cartella.mkdir(parents=True)
    (cartella / "errori.md").write_text("# Errori\n\n" + INTESTAZIONE + RIGA_OK, encoding="utf-8")
    (cartella / "errori-storiche.txt").write_text("", encoding="utf-8")
    (clone / "MAPPA.md").write_text("# Mappa\n", encoding="utf-8")
    (clone / "backend").mkdir()
    (clone / "backend" / "vecchio.py").write_text("import os\n", encoding="utf-8")  # già su main: non conta
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "Base")
    git(clone, "push", "-q", "origin", "HEAD:main")
    git(clone, "checkout", "-q", "-b", "lavoro")
    return clone


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    ruff = tmp_path / "ruffw"
    ruff.write_text(f'#!/usr/bin/env bash\nexec "{Path(sys.executable).as_posix()}" -m ruff "$@"\n',
                    encoding="utf-8", newline="\n")
    ruff.chmod(0o755)
    return {**os.environ, "RUFF": ruff.as_posix()}


def _hook(app: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run([BASH or "", ".githooks/pre-push"], cwd=app, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120, check=False)


def test_clean_repo_passes_and_prints_the_time(app: Path, env: dict[str, str]) -> None:
    out = _hook(app, env)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "Controlli prima del push:" in out.stdout and " s" in out.stdout


def test_broken_error_registry_blocks_the_push(app: Path, env: dict[str, str]) -> None:
    riga_rotta = "| 2 | Errore a quattro colonne | Banale | Processo |\n"
    registro = app / "docs" / "ottimizzazione" / "errori.md"
    registro.write_text(registro.read_text(encoding="utf-8") + riga_rotta, encoding="utf-8")
    git(app, "commit", "-qam", "Registro rotto")
    out = _hook(app, env)
    assert out.returncode == 1
    assert "registro degli errori" in out.stdout and "controlla_errori.py" in out.stdout
    assert "errori.md:" in out.stderr and "Push fermato" in out.stdout


def test_changed_python_file_with_lint_error_blocks(app: Path, env: dict[str, str]) -> None:
    commit(app, "backend/nuovo.py", "import os\nx=1\n", "File con import inutile")
    out = _hook(app, env)
    assert out.returncode == 1
    assert "ruff" in out.stdout and "nuovo.py" in out.stdout and "ruff check --fix" in out.stdout


def test_clean_changed_python_file_passes_and_old_bad_files_are_ignored(app: Path, env: dict[str, str]) -> None:
    commit(app, "backend/buono.py", "VALORE = 1\n", "File pulito")  # vecchio.py ha un errore ma non è cambiato
    out = _hook(app, env)
    assert out.returncode == 0, out.stdout + out.stderr


def test_install_twice_sets_hooks_path_once(app: Path) -> None:
    for _ in range(2):
        out = subprocess.run([BASH or "", "scripts/installa-hook.sh"], cwd=app, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=60, check=False)
        assert out.returncode == 0, out.stderr
    assert git(app, "config", "--local", "--get-all", "core.hooksPath") == ".githooks"
