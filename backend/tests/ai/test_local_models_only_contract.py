"""Contratto (spec Provider AI liberi §4.4): la privacy la decide solo `privacy.destination.route`.

Nessun `local_only` rimasto; `local_models_only` (formato a finestre di NuExtract, non privacy) solo in
`extract_ai._read_local`.
"""

import ast
from pathlib import Path

import searchjob

PACKAGE = Path(searchjob.__file__).parent


def _calls_with(keyword: str) -> list[str]:
    """`file:funzione` di ogni chiamata che passa `keyword=`."""
    found = []
    for path in sorted(PACKAGE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for func in ast.walk(tree):
            if not isinstance(func, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            for node in ast.walk(func):
                if isinstance(node, ast.Call) and any(k.arg == keyword for k in node.keywords):
                    found.append(f"{path.relative_to(PACKAGE).as_posix()}:{func.name}")
    return found


def test_no_local_only_left() -> None:
    assert _calls_with("local_only") == []
    hits = [p for p in PACKAGE.rglob("*.py") if "local_only" in p.read_text(encoding="utf-8")]
    assert hits == []


def test_local_models_only_is_used_only_by_the_windowed_reading() -> None:
    assert set(_calls_with("local_models_only")) == {"jobs/sources/extract_ai.py:_read_local"}
