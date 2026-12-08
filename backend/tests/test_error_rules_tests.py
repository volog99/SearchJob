"""Contratti del registro degli errori sui test e sugli script (il numero nel nome è quello della regola).

- 47: `threading` è un modulo di tutti: non si sostituisce `Thread` su di esso, si sostituisce il riferimento nel
  modulo provato (`monkeypatch.setattr(modulo, "threading", SimpleNamespace(...))`);
- 176: una fixture importata da un altro file di test porta `# noqa: F401`, se no `ruff --fix` la toglie;
- 472: ogni `monkeypatch.setattr` su un modulo del progetto punta a un nome che c'è (anche nei test saltati sul
  sistema in uso: si controlla senza eseguirli);
- 480: gli script scrivono sulla console solo testo che cp1252 sa rappresentare.

Lanciato come script con dei file di test (`.githooks/pre-push`) controlla su quelli la regola 305: gli import di
testa restano di libreria standard, così non servono pytest né l'ambiente del backend.
"""

import ast
import importlib
import re
import sys
import types
from pathlib import Path

BACKEND = Path(__file__).parents[1]
TESTS = BACKEND / "tests"
SCRIPTS = BACKEND.parent / "scripts"


def _files(root: Path) -> list[tuple[str, str]]:
    return [(p.relative_to(root).as_posix(), p.read_text(encoding="utf-8")) for p in sorted(root.rglob("*.py"))]


def _setattrs(tree: ast.Module) -> list[ast.Call]:
    return [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr == "setattr" and isinstance(n.func.value, ast.Name) and n.func.value.id == "monkeypatch"]


def _chain(expr: ast.expr) -> list[str]:
    if isinstance(expr, ast.Name):
        return [expr.id]
    if isinstance(expr, ast.Attribute) and (head := _chain(expr.value)):
        return [*head, expr.attr]
    return []


def _global_thread_patches(source: str) -> list[int]:
    found = []
    for call in _setattrs(ast.parse(source)):
        first = call.args[0] if call.args else None
        text = first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else ""
        second = call.args[1] if len(call.args) > 1 else None
        on_module = (first is not None and _chain(first)[-1:] == ["threading"] and isinstance(second, ast.Constant)
                     and second.value in ("Thread", "Timer"))
        if on_module or re.search(r"(^|\.)threading\.(Thread|Timer)$", text):
            found.append(call.lineno)
    return found


def test_47_threading_is_not_patched_globally() -> None:
    bad = [f"{name}:{line}" for name, source in _files(TESTS) for line in _global_thread_patches(source)]
    assert bad == [], f"threading.Thread sostituito per tutto il processo (regola 47): {bad}"


def _fixtures(source: str) -> set[str]:
    return {n.name for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef)
            and any("fixture" in ast.unparse(d) for d in n.decorator_list)}


def _unprotected_fixture_imports(source: str, fixtures_of: dict[str, set[str]]) -> list[str]:
    lines, found = source.splitlines(), []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.module in fixtures_of:
            for a in node.names:
                if a.name in fixtures_of[node.module] and "noqa" not in lines[a.lineno - 1] \
                        and "noqa" not in lines[node.lineno - 1]:
                    found.append(f"{a.lineno} {a.name}")
    return found


def test_176_imported_fixtures_are_protected_from_ruff_fix() -> None:
    fixtures_of = {"tests." + name[:-3].replace("/", "."): _fixtures(source) for name, source in _files(TESTS)}
    bad = [f"{name}:{x}" for name, source in _files(TESTS) for x in _unprotected_fixture_imports(source, fixtures_of)]
    assert bad == [], f"fixture importata senza # noqa: F401 (regola 176): {bad}"


def _project_modules(tree: ast.Module) -> dict[str, str]:
    """Nome locale → modulo del progetto importato nel file."""
    names: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and (node.module or "").startswith("searchjob"):
            for a in node.names:
                names[a.asname or a.name] = f"{node.module}.{a.name}"
        elif isinstance(node, ast.Import):
            names.update({a.asname: a.name for a in node.names if a.asname and a.name.startswith("searchjob")})
    return names


def _missing_targets(source: str) -> list[str]:
    tree, found = ast.parse(source), []
    modules = _project_modules(tree)
    for call in _setattrs(tree):
        if len(call.args) < 3 or any(k.arg == "raising" for k in call.keywords):
            continue
        chain, name = _chain(call.args[0]), call.args[1]
        if not chain or chain[0] not in modules or not isinstance(name, ast.Constant):
            continue
        try:
            target = importlib.import_module(modules[chain[0]])
        except ModuleNotFoundError:
            continue  # un oggetto importato da un modulo (classe, funzione), non un modulo
        for part in [*chain[1:], str(name.value)]:
            if not hasattr(target, part):
                found.append(f"{call.lineno} {'.'.join(chain)}.{name.value}")
                break
            target = getattr(target, part)
            if not isinstance(target, types.ModuleType):
                break  # oltre i moduli gli attributi possono nascere a runtime
    return found


def test_472_patched_names_exist_in_the_project_modules() -> None:
    bad = [f"{name}:{x}" for name, source in _files(TESTS) for x in _missing_targets(source)]
    assert bad == [], f"monkeypatch su un nome che il modulo non ha (regola 472, simbolo spostato?): {bad}"


def _unprintable(source: str) -> list[str]:
    """Testi passati a `print`/`write` della console che cp1252 non sa scrivere; chi passa a UTF-8 è a posto."""
    if "reconfigure(encoding=" in source:
        return []
    found = []
    for call in (n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)):
        called = ".".join(_chain(call.func))
        if called not in ("print", "sys.stdout.write", "sys.stderr.write", "out.write"):
            continue
        for text in (c.value for a in call.args for c in ast.walk(a)
                     if isinstance(c, ast.Constant) and isinstance(c.value, str)):
            try:
                text.encode("cp1252")
            except UnicodeEncodeError:
                found.append(f"{call.lineno} {text.strip()[:30]!r}")
    return found


def test_480_scripts_print_only_what_the_windows_console_can_write() -> None:
    bad = [f"{name}:{x}" for name, source in _files(SCRIPTS) for x in _unprintable(source)]
    assert bad == [], f"caratteri che la console di Windows non scrive (regola 480): {bad}"


# I controlli stessi, sul codice degli errori originali e su quello giusto.
def test_47_check_sees_the_original_patch() -> None:
    assert _global_thread_patches('monkeypatch.setattr(dev.threading, "Thread", F)\n'
                                  'monkeypatch.setattr("threading.Thread", F)\n') == [1, 2]
    assert _global_thread_patches('monkeypatch.setattr(dev, "threading", SimpleNamespace(Thread=F))\n') == []


def test_176_check_sees_the_removable_import() -> None:
    known = {"tests.a": {"profile"}}
    assert _unprotected_fixture_imports("from tests.a import profile\n", known) == ["1 profile"]
    assert _unprotected_fixture_imports("from tests.a import profile  # noqa: F401\nfrom tests.a import x\n", known) == []


def test_472_check_sees_a_symbol_moved_away() -> None:
    head = "from searchjob.core import clock\n"
    assert _missing_targets(head + 'monkeypatch.setattr(clock.threading, "Thread", F)\n') == ["2 clock.threading.Thread"]
    assert _missing_targets(head + 'monkeypatch.setattr(clock, "today_rome", F)\n') == []


def test_480_check_sees_the_arrow() -> None:
    assert _unprintable('print("fatto \\u2192 file")\n') != []  # prepr: ok, codice finto del test
    assert _unprintable('print("fatto, è così «ok»")\n') == []  # prepr: ok, codice finto del test


# E3, date e valori casuali nei test:
# - 31: niente `.replace(month=…)` o `year=` per costruire date (finiscono nel passato);
# - 80: «adesso» non si calcola al caricamento del file;
# - 305: un suffisso casuale che deve essere unico ha almeno 12 caratteri;
# - 531: nei test MCP il numero di un segnaposto dipende dai test di prima: si confronta con un'espressione.
_NOW = {"now", "today", "utcnow"}


def _shifted_dates(source: str) -> list[int]:
    return [n.lineno for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute) and n.func.attr == "replace"
            and any(k.arg in ("month", "year") for k in n.keywords)]


def _module_level_now(source: str) -> list[int]:
    found = []
    for node in ast.parse(source).body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
            found += [node.lineno for c in ast.walk(node.value) if isinstance(c, ast.Call)
                      and (chain := _chain(c.func))[-1:] and chain[-1] in _NOW
                      and {"datetime", "date"} & set(chain[:-1])]
    return found


def _short_suffixes(source: str) -> list[int]:
    return [source[: m.start()].count("\n") + 1
            for m in re.finditer(r"uuid4\(\)\.hex\[:(\d+)\]", source) if int(m[1]) < 12]


def _fixed_placeholders(source: str) -> list[int]:
    return [source[: m.start()].count("\n") + 1 for m in re.finditer(r"<[A-Z]+_\d+>", source)]


def _bad(check, root: Path = TESTS) -> list[str]:  # type: ignore[no-untyped-def]
    this = Path(__file__).name  # qui ci sono i sorgenti finti con gli errori
    return [f"{name}:{line}" for name, source in _files(root) if name != this for line in check(source)]


def test_31_test_dates_are_not_built_with_replace_month_or_year() -> None:
    assert _bad(_shifted_dates) == [], "date di test con replace(month/year) (regola 31): scrivile esplicite"
    assert _shifted_dates("a = now.replace(month=1)\nb = now.replace(hour=9)\n") == [1]


def test_80_now_is_not_computed_when_the_test_file_loads() -> None:
    assert _bad(_module_level_now) == [], "«adesso» calcolato al caricamento (regola 80): dentro il test"
    wrong = "NOW = datetime.now(UTC)\nTODAY: str = date.today().isoformat()\n"
    assert _module_level_now(wrong) == [1, 2]
    assert _module_level_now("NOW = datetime(2026, 11, 1)\ndef f():\n    now = datetime.now(UTC)\n") == []


def test_305_random_suffixes_have_at_least_12_characters() -> None:
    assert _bad(_short_suffixes) == [], "suffisso casuale corto (regola 305): usa hex[:12]"
    assert _short_suffixes("n = f'X {uuid.uuid4().hex[:6]}'\n") == [1]
    assert _short_suffixes("n = f'X {uuid.uuid4().hex[:12]}'\n") == []


def test_531_mcp_placeholders_are_not_compared_with_a_fixed_number() -> None:
    assert _fixed_placeholders("a = '<IBAN_2>'\n") == [1]
    assert _bad(_fixed_placeholders, TESTS / "mcp_server") == [], "segnaposto con numero fisso (regola 531)"
    assert _fixed_placeholders("assert link == 'https://wa.me/<TEL_1>'\n") == [1]
    assert _fixed_placeholders("assert re.search(r'<TEL_\\d+>', link)\n") == []


def _non_stdlib_imports(source: str) -> list[str]:
    """Import di testa fuori dalla libreria standard: l'hook lancia questo file senza l'ambiente del backend."""
    names = []
    for node in ast.parse(source).body:
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names.append("." if node.level else node.module or "")
    return [n for n in names if n.split(".")[0] not in sys.stdlib_module_names]


def test_305_the_hook_can_run_this_file_with_the_standard_library_only() -> None:
    assert _non_stdlib_imports(Path(__file__).read_text(encoding="utf-8")) == []
    assert _non_stdlib_imports("import ast\nimport pytest\nfrom searchjob.core import clock\nfrom . import x\n") == [
        "pytest", "searchjob.core", "."]


if __name__ == "__main__":
    short = [f"{name}:{line}" for name in sys.argv[1:] if Path(name).name != Path(__file__).name
             for line in _short_suffixes(Path(name).read_text(encoding="utf-8"))]
    sys.stdout.write("".join(f"{x} suffisso casuale corto (regola 305): usa hex[:12]\n" for x in short))
    sys.exit(1 if short else 0)
