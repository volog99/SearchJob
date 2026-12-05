"""Contratti dal registro degli errori (`docs/ottimizzazione/errori.md`): regole Grave e Critico che un controllo
sull'AST del codice fa rispettare. Il numero nel nome del test è quello della regola nel registro.

- 20: ogni client di rete (httpx, SMTP, IMAP, urlopen) ha un `timeout=` esplicito (`requests`: ruff S113);
- 69: file di testo (`open`, `read_text`, `write_text`) e sottoprocessi in modo testo dichiarano `encoding=`;
- 68 e 110: le rotte GET non scrivono nel database, non creano dati (`ensure_…`) e non leggono segreti
  (`get_secret`, che a cassaforte bloccata fallisce: per sapere se una chiave c'è si usa `has_secret`);
- 24: nei test un «non contiene» su `json.dumps(…)` usa `ensure_ascii=False`, se no accenti e `\\u200b`
  diventano sequenze ASCII e l'asserzione passa sempre.

Limite: si guarda solo il codice scritto lì (una rotta GET che chiama un servizio che scrive non si vede).
"""

import ast
from collections.abc import Iterator
from functools import cache
from pathlib import Path

BACKEND = Path(__file__).parents[1]
APP = BACKEND / "searchjob"
TESTS = BACKEND / "tests"


@cache
def _trees(root: Path) -> tuple[tuple[str, ast.Module], ...]:
    return tuple((p.relative_to(BACKEND).as_posix(), ast.parse(p.read_text(encoding="utf-8")))
                 for p in sorted(root.rglob("*.py")) if "alembic" not in p.parts)


def _calls(root: Path) -> Iterator[tuple[str, ast.Call]]:
    for name, tree in _trees(root):
        yield from ((name, n) for n in ast.walk(tree) if isinstance(n, ast.Call))


def _dotted(func: ast.expr) -> str:
    """`httpx.Client` per `httpx.Client(…)`, `MailBox` per `MailBox(…)`; vuoto per le altre forme."""
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        head = _dotted(func.value)
        return f"{head}.{func.attr}" if head else ""
    return ""


def _kw(call: ast.Call, name: str) -> ast.expr | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _spread(call: ast.Call) -> bool:
    return any(k.arg is None for k in call.keywords)  # **kwargs: il valore non si vede


def _is_true(expr: ast.expr | None) -> bool:
    return isinstance(expr, ast.Constant) and expr.value is True


NETWORK = {"httpx.Client", "httpx.AsyncClient", "httpx.get", "httpx.post", "httpx.put", "httpx.patch",
           "httpx.delete", "httpx.head", "httpx.request", "httpx.stream", "smtplib.SMTP", "smtplib.SMTP_SSL",
           "imaplib.IMAP4", "imaplib.IMAP4_SSL", "MailBox", "urlopen", "urllib.request.urlopen",
           "socket.create_connection"}


def test_20_network_clients_have_an_explicit_timeout() -> None:
    found = [(n, c) for n, c in _calls(APP) if _dotted(c.func) in NETWORK]
    missing = [f"{n}:{c.lineno} {_dotted(c.func)}" for n, c in found if _kw(c, "timeout") is None and not _spread(c)]
    assert len(found) >= 10, "il controllo non trova più i client di rete: aggiorna NETWORK"
    assert missing == [], f"client di rete senza timeout= (regola 20): {missing}"


SUBPROCESS = {f"subprocess.{f}" for f in ("run", "Popen", "check_output", "check_call", "call")}


def _binary_mode(call: ast.Call, position: int) -> bool:
    mode = call.args[position] if len(call.args) > position else _kw(call, "mode")
    return isinstance(mode, ast.Constant) and isinstance(mode.value, str) and "b" in mode.value


def test_69_text_files_declare_the_encoding() -> None:
    """`open(…)`, `….read_text()`, `….write_text()` in modo testo con `encoding=` (il `.open()` dei Path no: lo
    usano anche zip, PDF e immagini, che non hanno codifica)."""
    found, missing = 0, []
    for n, c in _calls(APP):
        f = c.func
        builtin_open = isinstance(f, ast.Name) and f.id == "open" and not _binary_mode(c, 1)
        text_io = isinstance(f, ast.Attribute) and f.attr in ("read_text", "write_text")
        if builtin_open or text_io:
            found += 1
            if _kw(c, "encoding") is None and not _spread(c):
                missing.append(f"{n}:{c.lineno}")
    assert found >= 20, "il controllo non trova più le letture di file"
    assert missing == [], f"file di testo senza encoding= (regola 69, su Windows è cp1252): {missing}"


def test_69_text_subprocesses_declare_the_encoding() -> None:
    found = [(n, c) for n, c in _calls(APP) if _dotted(c.func) in SUBPROCESS]
    text = [(n, c) for n, c in found if _is_true(_kw(c, "text")) or _is_true(_kw(c, "universal_newlines"))]
    missing = [f"{n}:{c.lineno}" for n, c in text if _kw(c, "encoding") is None and not _spread(c)]
    assert len(text) >= 3, "il controllo non trova più i sottoprocessi in modo testo"
    assert missing == [], f"sottoprocesso text=True senza encoding= (regola 69, su Windows è cp1252): {missing}"


SESSION_NAMES = {"session", "db"}
WRITES = {"commit", "add", "add_all", "delete", "flush", "merge"}
# Rotte GET che oggi scrivono: si tolgono da qui quando si sistemano (il test fallisce se una non scrive più).
EXEMPT = {
    ("searchjob/api/routes/jobs.py", "list_jobs"): "aggiorna le etichette di freschezza degli annunci (T8)",
    ("searchjob/api/routes/sources.py", "list_sources"): "crea le fonti predefinite al primo elenco",
}


def _get_routes() -> Iterator[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]:
    for name, tree in _trees(APP):
        for fn in ast.walk(tree):
            if isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef) and any(
                    isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr == "get"
                    and isinstance(d.func.value, ast.Name) and d.func.value.id.endswith(("router", "app"))
                    for d in fn.decorator_list):
                yield name, fn


def _writes(fn: ast.AST) -> list[str]:
    out = []
    for c in (n for n in ast.walk(fn) if isinstance(n, ast.Call)):
        f = c.func
        called = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
        on_session = isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in SESSION_NAMES
        if (on_session and called in WRITES) or called == "get_secret" or called.startswith("ensure"):
            out.append(f"{c.lineno} {called}")
    return out


def test_68_110_get_routes_neither_write_nor_read_secrets() -> None:
    routes = list(_get_routes())
    found = {(n, fn.name): w for n, fn in routes if (w := _writes(fn))}
    new = {k: v for k, v in found.items() if k not in EXEMPT}
    assert len(routes) >= 50, "il controllo non trova più le rotte GET"
    assert new == {}, f"rotte GET che scrivono, creano dati o leggono segreti (regole 68 e 110): {new}"
    assert set(EXEMPT) <= set(found), "una rotta in EXEMPT non scrive più: toglila dall'elenco"


def _ascii_literal(expr: ast.expr) -> bool:
    return isinstance(expr, ast.Constant) and isinstance(expr.value, str) and expr.value.isascii()


def test_24_not_in_json_dumps_uses_ensure_ascii_false() -> None:
    bad = []
    for name, tree in _trees(TESTS):
        for cmp in (n for n in ast.walk(tree) if isinstance(n, ast.Compare)):
            operands = [cmp.left, *cmp.comparators]
            for i, op in enumerate(cmp.ops):
                right = operands[i + 1]
                if (isinstance(op, ast.NotIn) and isinstance(right, ast.Call) and _dotted(right.func) == "json.dumps"
                        and not (isinstance(k := _kw(right, "ensure_ascii"), ast.Constant) and k.value is False)
                        and not _ascii_literal(operands[i])):
                    bad.append(f"{name}:{cmp.lineno}")
    assert bad == [], f"«non contiene» su json.dumps senza ensure_ascii=False (regola 24): {bad}"
