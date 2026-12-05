"""Contratti dal registro degli errori (`docs/ottimizzazione/errori.md`): regole Grave e Critico che un controllo
sull'AST del codice fa rispettare. Il numero nel nome del test è quello della regola nel registro.

- 20: ogni client di rete (httpx, SMTP, IMAP, urlopen) ha un `timeout=` esplicito e non `None` (`requests`: ruff S113);
- 69: file di testo (`open`, `read_text`, `write_text`) e sottoprocessi in modo testo dichiarano `encoding=`;
- 68 e 110: le rotte GET non scrivono nel database, non creano dati (`ensure_…`) e non leggono segreti
  (`get_secret`, che a cassaforte bloccata fallisce: per sapere se una chiave c'è si usa `has_secret`);
- 24: nei test un «non contiene» su `json.dumps(…)` usa `ensure_ascii=False`, se no accenti e `\\u200b`
  diventano sequenze ASCII e l'asserzione passa sempre.

Le chiamate si confrontano col nome completo, risolvendo gli import del file (`from subprocess import run` e
`import subprocess as sp` danno `subprocess.run`); i controlli hanno test propri su sorgenti finti (in fondo).
Limiti: la mappa degli import vale per tutto il file (senza ambiti, e un alias per assegnazione come
`get = httpx.get` non si segue); un timeout passato in posizione (`smtplib.SMTP(h, p, n, 10)`) non si vede e
conta come assente; si guarda solo il codice scritto lì (una rotta GET che chiama un servizio che scrive non si vede).
"""

import ast
from collections.abc import Iterator
from functools import cache
from pathlib import Path

BACKEND = Path(__file__).parents[1]
APP = BACKEND / "searchjob"
TESTS = BACKEND / "tests"


Files = tuple[tuple[str, ast.Module], ...]


@cache
def _trees(root: Path) -> Files:
    return tuple((p.relative_to(BACKEND).as_posix(), ast.parse(p.read_text(encoding="utf-8")))
                 for p in sorted(root.rglob("*.py")) if "alembic" not in p.parts)


def _imports(tree: ast.Module) -> dict[str, str]:
    """Nome locale → nome completo: `import x as z` dà `z → x`, `from x import y as w` dà `w → x.y`. Gli import
    relativi tengono i punti (`.net.MailBox`), così un nome del progetto non si scambia per uno della libreria."""
    names: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                head = a.name.split(".")[0]
                names[a.asname or head] = a.name if a.asname else head
        elif isinstance(node, ast.ImportFrom):
            module = "." * node.level + (node.module or "")
            for a in node.names:
                names[a.asname or a.name] = f"{module}.{a.name}"
    return names


def _resolve(func: ast.expr, imports: dict[str, str]) -> str:
    """Il nome completo della funzione chiamata: `Client()` dopo `from httpx import Client` è `httpx.Client`."""
    head, dot, rest = _dotted(func).partition(".")
    return imports.get(head, head) + dot + rest


def _calls(files: Files) -> Iterator[tuple[str, ast.Call, str]]:
    for name, tree in files:
        imports = _imports(tree)
        yield from ((name, n, _resolve(n.func, imports)) for n in ast.walk(tree) if isinstance(n, ast.Call))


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


NETWORK = {*(f"{m}.{f}" for m in ("httpx", "httpx2")  # httpx2: il fork usato dal client MCP
             for f in ("Client", "AsyncClient", "get", "post", "put", "patch", "delete", "head", "options", "request",
                       "stream")),
           *(f"imap_tools{m}.{f}" for m in ("", ".mailbox") for f in ("MailBox", "MailBoxTls", "MailBoxUnencrypted")),
           "smtplib.SMTP", "smtplib.SMTP_SSL", "imaplib.IMAP4", "imaplib.IMAP4_SSL", "urllib.request.urlopen",
           "http.client.HTTPConnection", "http.client.HTTPSConnection", "socket.create_connection"}


def _no_value(expr: ast.expr | None) -> bool:
    return expr is None or (isinstance(expr, ast.Constant) and expr.value is None)


def _network_without_timeout(files: Files) -> tuple[int, list[str]]:
    """Client di rete trovati e quelli senza un `timeout=` vero (`timeout=None` è senza limite, come non darlo)."""
    found = [(n, c, f) for n, c, f in _calls(files) if f in NETWORK]
    return len(found), [f"{n}:{c.lineno} {f}" for n, c, f in found if _no_value(_kw(c, "timeout")) and not _spread(c)]


def test_20_network_clients_have_an_explicit_timeout() -> None:
    found, missing = _network_without_timeout(_trees(APP))
    assert found >= 10, "il controllo non trova più i client di rete: aggiorna NETWORK"
    assert missing == [], f"client di rete senza timeout= o con timeout=None (regola 20): {missing}"


SUBPROCESS = {f"subprocess.{f}" for f in ("run", "Popen", "check_output", "check_call", "call")}
OPEN = {"open", "io.open", "builtins.open", "codecs.open"}  # `open` da solo: quella di Python, non importata


def _binary_mode(call: ast.Call, position: int) -> bool:
    mode = call.args[position] if len(call.args) > position else _kw(call, "mode")
    return isinstance(mode, ast.Constant) and isinstance(mode.value, str) and "b" in mode.value


def _text_files_without_encoding(files: Files) -> tuple[int, list[str]]:
    """`open(…)`, `….read_text()`, `….write_text()` in modo testo senza `encoding=` (il `.open()` dei Path no: lo
    usano anche zip, PDF e immagini, che non hanno codifica)."""
    found, missing = 0, []
    for n, c, f in _calls(files):
        text_open = f in OPEN and not _binary_mode(c, 1)
        text_io = isinstance(c.func, ast.Attribute) and c.func.attr in ("read_text", "write_text")
        if text_open or text_io:
            found += 1
            if _kw(c, "encoding") is None and not _spread(c):
                missing.append(f"{n}:{c.lineno}")
    return found, missing


def test_69_text_files_declare_the_encoding() -> None:
    found, missing = _text_files_without_encoding(_trees(APP))
    assert found >= 20, "il controllo non trova più le letture di file"
    assert missing == [], f"file di testo senza encoding= (regola 69, su Windows è cp1252): {missing}"


def _text_subprocesses_without_encoding(files: Files) -> tuple[int, list[str]]:
    found = [(n, c) for n, c, f in _calls(files) if f in SUBPROCESS]
    text = [(n, c) for n, c in found if _is_true(_kw(c, "text")) or _is_true(_kw(c, "universal_newlines"))]
    return len(text), [f"{n}:{c.lineno}" for n, c in text if _kw(c, "encoding") is None and not _spread(c)]


def test_69_text_subprocesses_declare_the_encoding() -> None:
    found, missing = _text_subprocesses_without_encoding(_trees(APP))
    assert found >= 3, "il controllo non trova più i sottoprocessi in modo testo"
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


# Contratto dei controlli 20 e 69 stessi: sorgenti finti con tutte le forme di import e i falsi positivi.
def _src(code: str) -> Files:
    return (("finto.py", ast.parse(code)),)


def test_20_check_sees_imports_in_every_form() -> None:
    code = ("import httpx\nimport httpx as hx\nfrom httpx import Client\nfrom httpx import AsyncClient as AC\n"
            "from urllib.request import urlopen\nimport imap_tools\nimport urllib.request\n"
            "httpx.get('u')\nhx.post('u')\nClient()\nAC()\nurlopen('u')\nimap_tools.MailBox('h')\n"
            "urllib.request.urlopen('u')\nimport httpx2\nfrom imap_tools.mailbox import MailBox as MB\n"
            "httpx2.AsyncClient()\nMB('h')\n")
    found, missing = _network_without_timeout(_src(code))
    assert (found, len(missing)) == (9, 9)


def test_20_check_rejects_timeout_none_and_accepts_a_value() -> None:
    code = "from httpx import Client\nClient(timeout=None)\nClient(timeout=10)\nClient(**opts)\n"
    assert _network_without_timeout(_src(code)) == (3, ["finto.py:2 httpx.Client"])


def test_20_check_ignores_local_names() -> None:
    code = "def Client(): ...\ndef urlopen(u): ...\nClient()\nurlopen('u')\nfrom .imap_tools import MailBox\nMailBox('h')\n"
    assert _network_without_timeout(_src(code)) == (0, [])


def test_69_check_sees_subprocess_in_every_form() -> None:
    code = ("import subprocess\nimport subprocess as sp\nfrom subprocess import run\nfrom subprocess import Popen as P\n"
            "subprocess.run(a, text=True)\nsp.check_output(a, text=True)\nrun(a, text=True)\nP(a, text=True)\n"
            "run(a, text=True, encoding='utf-8')\n")
    assert _text_subprocesses_without_encoding(_src(code)) == (5, ["finto.py:5", "finto.py:6", "finto.py:7",
                                                                    "finto.py:8"])


def test_69_check_ignores_a_local_run() -> None:
    for code in ("def run(a, text): ...\nrun(a, text=True)\n", "from .subprocess import run\nrun(a, text=True)\n"):
        assert _text_subprocesses_without_encoding(_src(code)) == (0, [])


def test_69_check_sees_open_in_every_form() -> None:
    code = ("import io\nimport codecs as c\nfrom io import open as io_open\nfrom os import open as os_open\n"
            "open(p)\nio.open(p)\nc.open(p)\nio_open(p)\nopen(p, 'rb')\nos_open(p, 0)\np.read_text()\n"
            "open(p, encoding='utf-8')\n")
    assert _text_files_without_encoding(_src(code)) == (6, ["finto.py:5", "finto.py:6", "finto.py:7", "finto.py:8",
                                                            "finto.py:11"])
