"""Cricchetto dei confini tra moduli: gli import di file interni di un altro modulo non possono crescere.

Regola (semplice di proposito): in `searchjob/<modulo>/…` conta ogni import di `searchjob.<altro>.<file>`
(anche nella forma `from searchjob.<altro> import <file>`), con `<altro>` diverso da `<modulo>`. Non contano:
- i moduli pubblici dichiarati: `__init__.py` di ogni modulo (`from searchjob.<altro> import Nome`),
  i file `models`, `service`, `api`, `schemas` e `ai.runner`;
- il modulo `core` (infrastruttura comune) come destinazione;
- i file dello strato `api/` e quelli in cima a `searchjob/` (`main.py`…), che compongono tutti i moduli.
La base è in `backend/confini-base.txt`: se il numero sale il test fallisce; se scende va abbassata (si scrive
il numero nuovo nel file), così il miglioramento non si perde. Misura iniziale nell'inventario del 02/12/2026.
"""

import ast
from functools import cache
from pathlib import Path

ROOT = Path(__file__).parents[1] / "searchjob"
BASE_FILE = Path(__file__).parents[1] / "confini-base.txt"
PUBLIC_FILES = {"models", "service", "api", "schemas"}
PUBLIC_MODULES = {("ai", "runner"), ("settings", "places_quota")}  # interfacce piccole e dichiarate


@cache
def _submodules(package: str) -> set[str]:
    """Nomi dei file e sottocartelle del modulo, confrontati alla lettera: su Windows `exists()` ignora le
    maiuscole e `Sheet` (la classe) sembrerebbe il file `sheet.py`."""
    folder = ROOT / package
    return {p.stem for p in folder.iterdir() if p.suffix == ".py" or (p / "__init__.py").exists()} if folder.is_dir() else set()


def _is_submodule(package: str, name: str) -> bool:
    return name in _submodules(package)


def _targets(node: ast.AST) -> list[list[str]]:
    """Moduli importati da un nodo, come `["searchjob", modulo, file, …]`."""
    if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
        parts = node.module.split(".")
        if parts[0] != "searchjob" or len(parts) < 2:
            return []
        if len(parts) >= 3:
            return [parts]
        return [[*parts, a.name] for a in node.names if _is_submodule(parts[1], a.name)]
    if isinstance(node, ast.Import):
        return [a.name.split(".") for a in node.names if a.name.startswith("searchjob.") and a.name.count(".") >= 2]
    return []


def internal_imports() -> list[str]:
    """Elenco `file: searchjob.altro.file` degli import che violano un confine."""
    found: list[str] = []
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT).parts
        if len(rel) == 1 or rel[0] == "api":
            continue
        own = rel[0]
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            for parts in _targets(node):
                other, file = parts[1], parts[2]
                if other in (own, "core") or file in PUBLIC_FILES or (other, file) in PUBLIC_MODULES:
                    continue
                found.append(f"{'/'.join(rel)}: {'.'.join(parts)}")
    return found


def test_internal_imports_only_go_down() -> None:
    base = int(BASE_FILE.read_text(encoding="utf-8").strip())
    found = internal_imports()
    assert len(found) <= base, (
        f"{len(found)} import di interni di altri moduli, la base è {base}. Importa dal modulo pubblico "
        f"(`from searchjob.<modulo> import Nome`, esportato nel suo __init__.py). Elenco:\n" + "\n".join(found))
    assert len(found) == base, f"Gli import interni sono scesi a {len(found)}: scrivi {len(found)} in confini-base.txt"


def test_rule_counts_both_import_forms() -> None:
    nodes = ast.parse("from searchjob.cv.fidelity import check_fidelity\nfrom searchjob.cv import fidelity\n"
                      "from searchjob.cv import html_to_pdf\nimport searchjob.cv.fidelity\n"
                      "from searchjob.profiles import Sheet\n").body
    assert [_targets(n) for n in nodes] == [[["searchjob", "cv", "fidelity"]], [["searchjob", "cv", "fidelity"]], [],
                                            [["searchjob", "cv", "fidelity"]], []]  # Sheet è una classe, non sheet.py
