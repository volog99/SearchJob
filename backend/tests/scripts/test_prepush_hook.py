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
    (clone / "backend" / "searchjob").mkdir(parents=True)
    (clone / "backend" / "searchjob" / "vecchio.py").write_text("import os\n", encoding="utf-8")  # già su main: non conta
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
    return subprocess.run([BASH or "", ".githooks/pre-push"], cwd=app, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL,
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
    commit(app, "backend/searchjob/nuovo.py", "import os\nx=1\n", "File con import inutile")
    out = _hook(app, env)
    assert out.returncode == 1
    assert "ruff" in out.stdout and "nuovo.py" in out.stdout and "ruff check --fix" in out.stdout


def test_clean_changed_python_file_passes_and_old_bad_files_are_ignored(app: Path, env: dict[str, str]) -> None:
    commit(app, "backend/searchjob/buono.py", "VALORE = 1\n", "File pulito")  # vecchio.py ha un errore ma non è cambiato
    out = _hook(app, env)
    assert out.returncode == 0, out.stdout + out.stderr


def test_install_twice_sets_hooks_path_once(app: Path) -> None:
    for _ in range(2):
        out = subprocess.run([BASH or "", "scripts/installa-hook.sh"], cwd=app, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                             encoding="utf-8", errors="replace", timeout=60, check=False)
        assert out.returncode == 0, out.stderr
    assert git(app, "config", "--local", "--get-all", "core.hooksPath") == ".githooks"


def test_alembic_migration_with_lint_error_is_not_linted(app: Path, env: dict[str, str]) -> None:
    # come il pyproject vero (`exclude = ["alembic"]`): il percorso sta in `searchjob`, quindi lo ferma solo ruff
    (app / "backend" / "pyproject.toml").write_text('[tool.ruff]\nexclude = ["alembic"]\n', encoding="utf-8")
    (app / "backend" / "searchjob" / "alembic" / "versions").mkdir(parents=True)
    commit(app, "backend/searchjob/alembic/versions/0001_x.py", "import os\n", "Migrazione con import inutile")
    out = _hook(app, env)
    assert out.returncode == 0, out.stdout + out.stderr


def test_file_name_with_spaces_is_linted_whole(app: Path, env: dict[str, str]) -> None:
    commit(app, "backend/searchjob/con spazi.py", "import os\n", "Nome con spazi")
    out = _hook(app, env)
    assert out.returncode == 1 and "con spazi.py" in out.stdout


def test_branch_deletion_skips_the_checks(app: Path, env: dict[str, str]) -> None:
    registro = app / "docs" / "ottimizzazione" / "errori.md"
    registro.write_text(registro.read_text(encoding="utf-8") + "| 2 | rotta |\n", encoding="utf-8")
    git(app, "commit", "-qam", "Registro rotto")
    zeri = "0" * 40
    out = subprocess.run([BASH or "", ".githooks/pre-push"], cwd=app, env=env, capture_output=True, text=True,
                         input=f"(delete) {zeri} refs/heads/x {git(app, 'rev-parse', 'HEAD')}\n", timeout=120,
                         encoding="utf-8", errors="replace", check=False)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "Cancellazione" in out.stdout


def test_pushed_sha_is_used_instead_of_head(app: Path, env: dict[str, str]) -> None:
    buono = git(app, "rev-parse", "HEAD")
    commit(app, "backend/searchjob/nuovo.py", "import os\n", "Commit con errore, non spinto")
    out = subprocess.run([BASH or "", ".githooks/pre-push"], cwd=app, env=env, capture_output=True, text=True,
                         input=f"refs/heads/lavoro {buono} refs/heads/lavoro {'0' * 40}\n", timeout=120,
                         encoding="utf-8", errors="replace", check=False)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "non sul commit che parte" in out.stdout


def test_changed_test_file_with_short_random_suffix_blocks(app: Path, env: dict[str, str]) -> None:
    controllo = "backend/tests/test_error_rules_tests.py"  # il controllo vero della CI, già su main nel clone finto
    (app / "backend" / "tests").mkdir(parents=True)
    shutil.copy(ROOT / controllo, app / controllo)
    corto, lungo = (f"uuid.uuid4().hex[:{n}]" for n in (4, 12))  # composti: la regola 305 guarda anche questo file
    (app / "backend" / "tests" / "test_vecchio.py").write_text(f"import uuid\nA = {corto}\n", encoding="utf-8")
    git(app, "add", "-A")
    git(app, "commit", "-qm", "Controllo e file vecchio")
    git(app, "push", "-q", "origin", "HEAD:main")
    commit(app, "backend/tests/test_nuovo.py", f"import uuid\n\nB = {lungo}\n", "Suffisso lungo")
    out = _hook(app, env)
    assert out.returncode == 0, out.stdout + out.stderr
    commit(app, "backend/tests/test_nuovo.py", f"import uuid\n\nB = {corto}\n", "Suffisso corto")
    out = _hook(app, env)
    assert out.returncode == 1, out.stdout + out.stderr
    assert "regola 305" in out.stdout and "tests/test_nuovo.py:3" in out.stdout
    assert "test_vecchio" not in out.stdout


def _con_controllo(app: Path) -> str:
    """Pubblica sul clone finto il controllo vero della CI; torna il suo percorso."""
    controllo = "backend/tests/test_error_rules_tests.py"
    (app / "backend" / "tests").mkdir(parents=True)
    shutil.copy(ROOT / controllo, app / controllo)
    git(app, "add", "-A")
    git(app, "commit", "-qm", "Controllo")
    git(app, "push", "-q", "origin", "HEAD:main")
    return controllo


def test_rule_305_reads_the_pushed_commit_not_the_working_tree(app: Path, env: dict[str, str]) -> None:
    controllo = _con_controllo(app)
    # il controllo stesso contiene sorgenti finti con l'errore: se cambia resta escluso
    commit(app, controllo, (app / controllo).read_text(encoding="utf-8") + "# modifica\n", "Controllo cambiato")
    out = _hook(app, env)
    assert out.returncode == 0, out.stdout + out.stderr
    commit(app, "backend/tests/test_nuovo.py", f"import uuid\n\nB = uuid.uuid4().hex[:{4}]\n", "Suffisso corto")
    (app / "backend" / "tests" / "test_nuovo.py").unlink()  # cancellato solo in locale: il commit che parte lo ha
    out = _hook(app, env)
    assert out.returncode == 1, out.stdout + out.stderr
    assert "tests/test_nuovo.py:3" in out.stdout
    assert "Traceback" not in out.stdout + out.stderr


def test_rule_305_sees_files_with_non_ascii_names(app: Path, env: dict[str, str]) -> None:
    _con_controllo(app)
    commit(app, "backend/tests/test_città.py", f"import uuid\n\nB = uuid.uuid4().hex[:{4}]\n", "Nome accentato")
    out = _hook(app, env)
    assert out.returncode == 1, out.stdout + out.stderr
    assert "tests/test_citt" in out.stdout and "regola 305" in out.stdout
