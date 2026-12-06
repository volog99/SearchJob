"""Mappa del codice (`MAPPA.md`): generatore e controllo, su un albero finto più un giro sulla mappa vera."""

import importlib.util
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


genera = _load("genera_mappa")
controlla = _load("controlla_mappa")

FILES = {
    "backend/searchjob/core/__init__.py": "",
    "backend/searchjob/core/db.py": "x = 1\ny = 2\n",
    "backend/searchjob/notes/__init__.py": "",
    "backend/searchjob/notes/service.py": "from searchjob.core import db\nimport os\n",
    "backend/searchjob/api/routes/notes.py": (
        'from fastapi import APIRouter\nrouter = APIRouter(prefix="/notes")\n\n\n'
        '@router.get("/")\ndef lista(): ...\n\n\n@router.post("/{id}/x")\ndef fa(): ...\n'
    ),
    "backend/tests/test_x.py": "def test_x(): ...\n",
    "docs/idee.md": "# no\n",
    "roles/cacciatore/role.yaml": "name: cacciatore\n",
    "roles/cacciatore/system.md": "Sei un cacciatore\n",
    "frontend/src/routes/_layout/annunci.tsx": "export const Route = 1\n",
    "frontend/src/components/Jobs/Lista.tsx": "import { a } from '@/lib/utils'\n",
    "frontend/tests/e2e.spec.ts": "x\n",
    "scripts/check.sh": "echo\n",
    "scripts/setup_env.py": "print('x')\n",
}


@pytest.fixture
def tree(tmp_path: Path) -> tuple[Path, list[str]]:
    for rel, body in FILES.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return tmp_path, sorted(FILES)


def test_runtime_files_exclude_tests_docs_and_dev_scripts(tree) -> None:
    _, tracked = tree
    got = genera.runtime_files(tracked)
    assert "backend/searchjob/core/db.py" in got
    assert "roles/cacciatore/role.yaml" in got
    assert "scripts/setup_env.py" in got
    assert "frontend/src/components/Jobs/Lista.tsx" in got
    for out in ("backend/tests/test_x.py", "docs/idee.md", "frontend/tests/e2e.spec.ts", "scripts/check.sh"):
        assert out not in got


def test_pattern_star_does_not_cross_directories_but_double_star_does() -> None:
    assert genera.matches("backend/searchjob/core/*.py", "backend/searchjob/core/db.py")
    assert not genera.matches("backend/searchjob/core/*.py", "backend/searchjob/core/sub/db.py")
    assert genera.matches("frontend/src/components/Jobs/**", "frontend/src/components/Jobs/a/b.tsx")
    assert genera.matches("roles/cacciatore/role.yaml", "roles/cacciatore/role.yaml")
    assert not genera.matches("roles/cacciatore/role.yaml", "roles/cacciatore/system.md")


def test_parse_entries_reads_only_bullet_lines() -> None:
    text = "# T\n- `a/b.py` — fa una cosa\n  continua qui\nprosa `x` — no\n- `c/**` — altro\n"
    assert genera.parse_entries(text) == [("a/b.py", "fa una cosa continua qui"), ("c/**", "altro")]


def test_parse_entries_ignores_the_generated_block() -> None:
    text = f"- `a.py` — a mano\n{genera.INIZIO}\n- `dir/` — 2 file: x (3)\n{genera.FINE}\n- `b.py` — dopo\n"
    assert [p for p, _ in genera.parse_entries(text)] == ["a.py", "b.py"]


def test_generated_part_has_lines_imports_routes_roles_pages(tree) -> None:
    root, tracked = tree
    out = genera.genera(root, tracked)
    assert "db.py (2)" in out
    assert "notes → core" in out
    assert "GET /notes/" in out and "POST /notes/{id}/x" in out
    assert "cacciatore: 1 prompt" in out
    assert "/annunci" in out


def test_write_replaces_only_the_generated_block(tree) -> None:
    root, tracked = tree
    mappa = root / "MAPPA.md"
    mappa.write_text("# M\nA mano\n" + genera.INIZIO + "\nvecchio\n" + genera.FINE + "\nCoda a mano\n", encoding="utf-8")
    genera.scrivi(mappa, root, tracked)
    text = mappa.read_text(encoding="utf-8")
    assert "vecchio" not in text and "db.py (2)" in text
    assert text.startswith("# M\nA mano\n") and text.endswith("Coda a mano\n")


def test_check_passes_when_every_file_has_an_entry(tree) -> None:
    _, tracked = tree
    entries = [(p, "d") for p in genera.runtime_files(tracked)]
    assert controlla.check(tracked, entries) == []


def test_check_fails_for_file_without_entry(tree) -> None:
    _, tracked = tree
    run = genera.runtime_files(tracked)
    entries = [(p, "d") for p in run if not p.endswith("notes/service.py")]
    problems = controlla.check(tracked, entries)
    assert any("notes/service.py" in p and "senza voce" in p for p in problems)


def test_check_fails_for_entry_of_missing_file(tree) -> None:
    _, tracked = tree
    entries = [(p, "d") for p in genera.runtime_files(tracked)] + [("backend/searchjob/core/sparito.py", "x")]
    problems = controlla.check(tracked, entries)
    assert any("sparito.py" in p and "non esiste" in p for p in problems)


def test_check_fails_for_empty_description(tree) -> None:
    _, tracked = tree
    entries = [(p, "") for p in genera.runtime_files(tracked)]
    assert any("descrizione vuota" in p for p in controlla.check(tracked, entries))


def test_a_directory_pattern_covers_new_files_in_it(tree) -> None:
    _, tracked = tree
    entries = [("backend/searchjob/**", "tutto"), ("roles/**", "r"), ("scripts/setup_env.py", "s"),
               ("frontend/src/**", "f")]
    assert controlla.check([*tracked, "backend/searchjob/nuovo/x.py"], entries) == []


def test_real_map_covers_the_real_runtime() -> None:
    """La mappa vera: ogni file tracciato del runtime ha una voce e nessuna voce descrive un file sparito."""
    root = SCRIPTS.parent
    out = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True).stdout
    tracked = [t for t in out.split("\n") if t]
    text = (root / "MAPPA.md").read_text(encoding="utf-8")
    assert controlla.check(tracked, genera.parse_entries(text)) == []
