"""Copia personale (spec pulizia §2): `scripts/pulizia_copia.py` toglie commenti e docstring senza cambiare il codice,
non copia mai `data/` e `.env` e, se un file non si elabora con sicurezza, lo copia intatto e lo segnala."""

import ast
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parents[3]
SPEC = importlib.util.spec_from_file_location("pulizia_copia", REPO / "scripts" / "pulizia_copia.py")
pc = importlib.util.module_from_spec(SPEC)  # type: ignore[arg-type]
sys.modules["pulizia_copia"] = pc
SPEC.loader.exec_module(pc)  # type: ignore[union-attr]

PY = '''#!/usr/bin/env python
# Adattato da progetto-finto/x.py (MIT, © 2024 Mario Bianchi)
"""Modulo di prova."""

import re  # noqa: F401
URL = "http://esempio.it/#ancora"  # un commento dopo il codice
TESTO = """riga
# non è un commento
"""


class Vuota:
    """Solo docstring."""


def f(x: int) -> int:  # type: ignore[misc]
    """Docstring
    su più righe."""
    # commento intero
    return x + 1  # fine
'''


def test_python_loses_comments_and_docstrings_but_keeps_the_code() -> None:
    out, note = pc.clean_text("m.py", PY)
    assert note is None
    assert "Adattato" not in out and "Bianchi" not in out and "Docstring" not in out and "Modulo di prova" not in out
    assert "commento" not in out.replace("# non è un commento", "") and "noqa" not in out
    assert "# type: ignore[misc]" in out  # decisione 2: resta, mypy ne ha bisogno
    assert '"http://esempio.it/#ancora"' in out and "# non è un commento\n" in out
    assert "class Vuota:\n    pass" in out
    tree = ast.parse(out)
    ns: dict[str, object] = {}
    exec(compile(tree, "m.py", "exec"), ns)
    assert ns["f"](1) == 2  # type: ignore[operator]
    assert not [line for line in out.splitlines() if line != line.rstrip()]


def test_python_that_does_not_parse_is_copied_intact_and_reported() -> None:
    text = "def f(:\n    # commento\n"
    out, note = pc.clean_text("rotto.py", text)
    assert out == text and note == "copiato intatto: il codice Python non si legge"  # mai il nome dell'eccezione
    assert pc.clean_text("d.yaml", "a: [\n") == ("a: [\n", "copiato intatto: formato non riconosciuto")
    assert pc.clean_text("p.toml", "a = \n")[1] == "copiato intatto: la configurazione non si legge"


def test_docstrings_stay_where_the_code_reads_them() -> None:
    out, _ = pc.clean_text("t.py", PY, keep_docstrings=True)
    assert "Docstring" in out and "commento intero" not in out


def test_yaml_comments_go_and_the_data_stays_the_same() -> None:
    import yaml

    text = "# Adattato da progetto-finto (MIT)\nchiave: valore  # nota\nurl: 'http://x/#y'\nblocco: |\n  # testo vero\n  riga\n"
    out, note = pc.clean_text("d.yaml", text)
    assert note is None and "Adattato" not in out and "nota" not in out
    assert yaml.safe_load(out) == yaml.safe_load(text)


def test_toml_and_ini_comments_go_with_the_same_values() -> None:
    import configparser
    import tomllib

    toml = '# commento\n[a]\nb = "x # non commento"  # sì commento\n'
    out, note = pc.clean_text("p.toml", toml)
    assert note is None and "sì commento" not in out and tomllib.loads(out) == tomllib.loads(toml)
    ini = "# commento\n[alembic]\nscript_location = searchjob/alembic\n"
    out, note = pc.clean_text("alembic.ini", ini)
    parsed = [configparser.ConfigParser(), configparser.ConfigParser()]
    parsed[0].read_string(ini)
    parsed[1].read_string(out)
    assert note is None and "commento" not in out and dict(parsed[0]["alembic"]) == dict(parsed[1]["alembic"])


def test_css_and_jinja_comments_go_strings_stay() -> None:
    css = '/* Adattato da progetto-finto */\na { content: "/* no */"; } /* fine */\n'
    out, _ = pc.clean_text("s.css", css)
    assert out == 'a { content: "/* no */"; }\n'
    j2 = "{# Adattato da progetto-finto #}\n<p>{{ x }}</p>{# nota #}\n"
    out, _ = pc.clean_text("t.html.j2", j2)
    assert out == "<p>{{ x }}</p>\n"


def test_powershell_loses_whole_line_comments_and_keeps_the_bom() -> None:
    ps1 = "\ufeff# SearchJob: avvio\n$a = 1  # resta\n# via\n$h = @\"\n# testo\n\"@\n"
    out, note = pc.clean_text("a.ps1", ps1)
    assert note is None and out.startswith("\ufeff") and "avvio" not in out and "# via" not in out
    assert "# testo" in out  # dentro una here-string è testo


def test_batch_files_lose_rem_lines_only() -> None:
    bat = "@echo off\r\nrem nota per chi sviluppa\r\n(\r\n  echo remoto\r\n)\r\n"
    assert pc.clean_text("Aggiorna SearchJob.bat", bat) == ("@echo off\r\n(\r\n  echo remoto\r\n)\r\n", None)


def test_unknown_formats_are_copied_intact() -> None:
    assert pc.clean_text("system.md", "# Titolo\ntesto\n") == ("# Titolo\ntesto\n", None)


def test_role_prompts_lose_only_the_note_on_top() -> None:
    prompt = "<!-- Adattato da progetto-finto/p.md\n     (MIT) -->\nSei il Revisore. <!-- non è la nota in cima -->\n"
    assert pc.clean_text("system.md", prompt, leading_note=True) == ("Sei il Revisore. <!-- non è la nota in cima -->\n",
                                                                     None)
    out, note = pc.clean_text("system.md", "Sei il Revisore.\n", leading_note=True)
    assert out == "Sei il Revisore.\n" and note and "manifest" in note


def _tree(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")


MANIFEST = """[copia]
**
[fuori]
docs/**
**/LICENSE
"""


def test_protected_paths_in_every_spelling_windows_accepts() -> None:
    for rel in ("data/x", "Data/x", "./data/x", "data./x", "data /x", "DATA. /x", ".env", ".ENV.",
                "data\\x", ".versione-personale.json"):
        assert pc.protected(rel), rel
    for rel in ("database/x", "backend/data/x", ".env.example", "metadata.py"):  # falsi positivi realistici
        assert not pc.protected(rel), rel


def test_copy_never_takes_data_or_env_even_if_the_manifest_says_everything(tmp_path: Path) -> None:
    src, dst = tmp_path / "sorgente", tmp_path / "copia"
    _tree(src, {"backend/searchjob/a.py": "x = 1  # c\n", "data/searchjob.db": "dati", ".env": "SECRET_KEY=finto",
                "backend/data/x.txt": "ok", "docs/a.md": "doc", "LICENSE": "lic", "scripts/versione-personale.manifest":
                MANIFEST})
    report = pc.make_copy(src, dst, pc.load_manifest(src / "scripts" / "versione-personale.manifest"),
                          commit="abc1234", ref="main", origin=Path("C:/Sviluppo"))
    files = sorted(p.relative_to(dst).as_posix() for p in dst.rglob("*") if p.is_file())
    assert "data/searchjob.db" not in files and ".env" not in files and "docs/a.md" not in files
    assert "LICENSE" not in files and "backend/data/x.txt" in files
    assert (dst / "backend/searchjob/a.py").read_text(encoding="utf-8") == "x = 1\n"
    index = json.loads((dst / pc.INDEX).read_text(encoding="utf-8"))
    assert index["commit"] == "abc1234" and index["sorgente"] == "C:/Sviluppo" and "backend/searchjob/a.py" in index["file"]
    assert report.intact == []


def test_manifest_order_and_sections(tmp_path: Path) -> None:
    path = tmp_path / "m"
    path.write_text("# nota\n[copia]\na/**  # tutto a\n[fuori]\na/x.txt\n[docstring]\na/m/*.py\n[facoltativi]\n"
                    "docs/e.md  la pagina mostra «assente»\n[ammessi]\njobspy  modulo e nome della fonte\n"
                    "[test-esclusi]\nbackend/tests/t.py::test_a  legge i commenti\n",
                    encoding="utf-8")
    m = pc.load_manifest(path)
    assert m.includes("a/b/c.py") and not m.includes("a/x.txt") and not m.includes("b/c.py")
    assert m.keeps_docstrings("a/m/x.py") and not m.keeps_docstrings("a/x.py")
    assert m.optional == {"docs/e.md": "la pagina mostra «assente»"} and m.allowed == {"jobspy": "modulo e nome della fonte"}
    assert m.skipped_tests == ["backend/tests/t.py::test_a"]


def _bun_typescript() -> bool:
    return shutil.which("bun") is not None and (REPO / "frontend" / "node_modules" / "typescript").is_dir()


@pytest.mark.skipif(not _bun_typescript(), reason="bun o typescript (frontend/node_modules) assenti")
def test_typescript_comments_go_directives_and_strings_stay(tmp_path: Path) -> None:
    tsx = ("// Adattato da progetto-finto/x.tsx (MIT)\n/** Componente. */\nexport function A() {\n"
           "  // @ts-expect-error prova voluta\n  const n: number = \"x\"\n  const u = \"http://a//b\" /* fine */\n"
           "  return (<div>{/* nota */}Vai a http://esempio.it <b>x</b> // testo JSX</div>)\n}\n")
    (tmp_path / "a.tsx").write_text(tsx, encoding="utf-8")
    out = subprocess.run(["bun", str(REPO / "scripts" / "pulizia_ts.mjs"), str(REPO / "frontend"), str(tmp_path / "a.tsx")],
                         capture_output=True, text=True, encoding="utf-8", timeout=120, check=False)
    assert out.returncode == 0, out.stderr
    text = (tmp_path / "a.tsx").read_text(encoding="utf-8")
    assert "Adattato" not in text and "Componente" not in text and "nota" not in text and "fine" not in text
    assert "@ts-expect-error" in text and '"http://a//b"' in text and "Vai a http://esempio.it <b>x</b> // testo JSX" in text
