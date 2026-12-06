"""`scripts/trasloco-controllo.sh`: trova i percorsi assoluti del PC rimasti nei file tracciati, su un repo finto."""

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "trasloco-controllo.sh"
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(BASH is None or shutil.which("git") is None, reason="servono bash e git")


def _repo(tmp_path: Path, files: dict[str, str]) -> Path:
    (tmp_path / "scripts").mkdir()
    shutil.copy(SCRIPT, tmp_path / "scripts" / "trasloco-controllo.sh")
    for rel, body in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    return tmp_path


def _run(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(BASH), "scripts/trasloco-controllo.sh", *args], cwd=repo, capture_output=True, text=True, encoding="utf-8"
    )


def test_clean_repo_exits_zero(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"AGENTS.md": "percorsi relativi: scripts/check.sh\n", ".claude/hooks/a.py": "x = 1\n"})
    out = _run(repo)
    assert out.returncode == 0 and "Nessun percorso" in out.stdout


def test_finds_project_and_user_paths_in_hooks_and_rules(tmp_path: Path) -> None:
    repo = _repo(
        tmp_path,
        {
            ".claude/hooks/a.py": 'ROOT = "C:\\\\Users\\\\finto\\\\Desktop\\\\SearchJob"\n',
            "AGENTS.md": "vai in /c/Users/finto/Desktop/SearchJob/docs\n",
            "scripts/x.sh": "cd /mnt/c/Users/altro/progetto\n",
        },
    )
    out = _run(repo)
    assert out.returncode == 1
    assert ".claude/hooks/a.py" in out.stdout and "AGENTS.md" in out.stdout and "scripts/x.sh" in out.stdout


def test_fake_paths_in_tests_are_not_reported(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"backend/tests/t.py": 'p = "C:/Users/persona-finta/segreto"\n'})
    assert _run(repo).returncode == 0


def test_docs_only_with_flag(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"docs/piano.md": "cartella Desktop\\SearchJob\n"})
    assert _run(repo).returncode == 0
    assert _run(repo, "--tutto").returncode == 1


def test_new_folder_option_ignores_paths_already_updated(tmp_path: Path) -> None:
    repo = _repo(tmp_path, {"AGENTS.md": "C:/Users/finto/Desktop/SearchJob-sviluppo/x\n"})
    assert _run(repo).returncode == 1
    assert _run(repo, "--nuovo", "SearchJob-sviluppo").returncode == 0
