"""Controlli della copia personale (spec pulizia §2): il manifest copre ogni file che il codice usa e nella copia non
resta nessun nome estraneo (progetti e autori terzi), ricavato da `third_party/`, `docs/riuso/` e righe «Adattato da»."""

import importlib.util
import sys
from pathlib import Path

SCRIPTS = Path(__file__).parents[3] / "scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("pulizia_controlli", SCRIPTS / "pulizia_controlli.py")
pk = importlib.util.module_from_spec(SPEC)  # type: ignore[arg-type]
SPEC.loader.exec_module(pk)  # type: ignore[union-attr]


def _tree(root: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    return root


SOURCE = {
    "third_party/Progetto-Finto/LICENSE": "MIT License\n\nCopyright (c) 2024 Mario Bianchi\n",
    "third_party/Progetto-Finto/SOURCE.md": "https://github.com/mbianchi/progetto-finto\n",
    "docs/riuso/mappa.md": "| **AltroLavoro** (gverdi) | cosa |\n",
    "backend/searchjob/a.py": "# Adattato da Copiato-Da/x.py (MIT, © 2025 Luca Neri)\nx = 1\n",
    "backend/uv.lock": '[[package]]\nname = "fastapi"\n',
    "frontend/package.json": '{"dependencies": {"react": "19"}}\n',
    "frontend/bun.lock": "{}\n",
    "frontend/src/vendor/leaflet/x.js": "export const L = 1\n",
}


def test_foreign_names_come_from_third_party_riuso_and_adapted_lines(tmp_path: Path) -> None:
    names = pk.foreign_names(_tree(tmp_path, SOURCE))
    for name in ("Progetto-Finto", "Mario Bianchi", "mbianchi", "AltroLavoro", "gverdi", "Copiato-Da", "Luca Neri"):
        assert name.lower() in {n.lower() for n in names}, name
    assert "fastapi" not in {n.lower() for n in names}


def test_scan_finds_names_in_any_spelling_and_skips_libraries_and_allowed(tmp_path: Path) -> None:
    src = _tree(tmp_path / "s", SOURCE)
    copy = _tree(tmp_path / "c", {
        "a.py": "x = 'progetto_finto'\n",
        "b.ts": "import L from './vendor/leaflet/x.js'\nconst react = 1\n",
        "c.yaml": "aiuto: https://github.com/gverdi/altrolavoro\n",
        "d.txt": "progetto-finto-bis e mario bianchi\n",
    })
    hits = pk.scan_names(copy, pk.foreign_names(src), allowed={"gverdi": "link di aiuto", "altrolavoro": "link"})
    files = sorted({h.split(":", 1)[0] for h in hits})
    assert files == ["a.py", "d.txt"]


def test_scan_ignores_words_that_only_contain_a_name(tmp_path: Path) -> None:
    copy = _tree(tmp_path / "c", {"a.py": "autoplay = 'neriluca'  # Lucaneri\n"})
    assert pk.scan_names(copy, {"autoply": "x", "Luca Neri": "y"}, allowed={}) == []


def test_excluded_tests_become_pytest_and_bun_arguments() -> None:
    import re

    tests = ["backend/tests/t.py::test_a", "frontend/tests/unit/r.test.ts::321: onSettled (regola)"]
    assert pk.skip_arguments(tests, frontend=False) == "--deselect=tests/t.py::test_a"
    pattern = re.compile(pk.skip_arguments(tests, frontend=True))
    assert not pattern.search("forme vietate > 321: onSettled (regola)") and pattern.search("forme vietate > 322: altro")
    assert re.compile(pk.skip_arguments([], frontend=True)).search("qualunque test")


def test_manifest_check_finds_files_the_code_uses_outside_the_list(tmp_path: Path) -> None:
    src = _tree(tmp_path, {
        "backend/searchjob/x/devlog.py": 'from pathlib import Path\nLOG = Path(__file__).resolve().parents[3] / "docs" / '
                                        '"errori.md"\nDOCS = Path(__file__).parents[3] / "docs"\n'
                                        'VOCI = DOCS / "collaudo" / "voci.json"\n',
        "docs/errori.md": "x", "docs/collaudo/voci.json": "[]", "docs/altro.md": "y",
        "scripts/windows/avvia.ps1": '. (Join-Path $PSScriptRoot "passi.ps1")\n& py (Join-Path $Root "scripts\\setup_env.py")\n',
        "scripts/windows/passi.ps1": "", "scripts/setup_env.py": "import avvio_passi\n", "scripts/avvio_passi.py": "",
        "Avvia SearchJob.bat": 'powershell -File "%~dp0scripts\\windows\\avvia.ps1"\r\n',
    })
    listed = ["Avvia SearchJob.bat", "backend/searchjob/x/devlog.py", "scripts/windows/avvia.ps1", "scripts/setup_env.py"]
    missing = pk.unlisted_references(src, listed, optional={"docs/errori.md": "la pagina dice «assente»"})
    assert sorted(missing) == ["docs/collaudo/voci.json", "scripts/avvio_passi.py", "scripts/windows/passi.ps1"]
    listed += ["docs/collaudo/voci.json", "scripts/avvio_passi.py", "scripts/windows/passi.ps1"]
    assert pk.unlisted_references(src, listed, optional={"docs/errori.md": "x"}) == {}
