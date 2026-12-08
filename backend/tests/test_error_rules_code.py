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
Si seguono anche gli alias per assegnazione (`get = httpx.get`, `op = open`) e il `timeout` passato in posizione.
Limiti (registro, errori 695 e 696): la mappa dei nomi vale per tutto il file, senza ambiti; non si seguono
attributi (`self.get = httpx.get`), tuple, `:=`, `with … as`, `or`, `partial` e `getattr`; di `A if x else B` si
guarda solo il primo ramo importato (anche per la posizione del timeout); si guarda solo il codice scritto lì (una
rotta GET che chiama un servizio che scrive non si vede).
"""

import ast
import re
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


SESSIONS = {"requests.Session", "requests.session"}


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
    # alias per assegnazione, nell'ordine del sorgente (`b = a` dopo `a = httpx.get`); il risultato di una chiamata no,
    # salvo una sessione di requests. In `A if x else B` vale il primo ramo che è un nome importato
    assigns = (n for n in ast.walk(tree) if isinstance(n, ast.Assign | ast.AnnAssign))
    for node in sorted(assigns, key=lambda n: n.lineno):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        value = node.value
        for option in [value.body, value.orelse] if isinstance(value, ast.IfExp) else [value]:
            if isinstance(option, ast.Call) and _resolve(option.func, names) in SESSIONS:
                full = "requests.Session()"
            elif option and ((head := _dotted(option).split(".")[0]) in names or head == "open"):
                full = _resolve(option, names)
            else:
                continue
            names.update({t.id: full for t in targets if isinstance(t, ast.Name)})
            break
    return names


def _resolve(func: ast.expr, imports: dict[str, str]) -> str:
    """Il nome completo della funzione chiamata: `Client()` dopo `from httpx import Client` è `httpx.Client`.
    `x.y` con `x` non importato (una variabile chiamata `requests`) non è di nessuna libreria: vuoto."""
    if (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Call)
            and _resolve(func.value.func, imports) in SESSIONS):
        return f"requests.Session().{func.attr}"
    head, dot, rest = _dotted(func).partition(".")
    if dot and head not in imports:
        return ""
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


VERBS = ("get", "post", "put", "patch", "delete", "head", "options", "request")
NETWORK = {*(f"{m}.{f}" for m in ("httpx", "httpx2")  # httpx2: il fork usato dal client MCP
             for f in ("Client", "AsyncClient", "stream", *VERBS)),
           # requests 2.34: `Session()` non accetta timeout, lo vogliono le sue richieste
           *(f"{m}.{f}" for m in ("requests", "requests.Session()") for f in VERBS),
           *(f"imap_tools{m}.{f}" for m in ("", ".mailbox") for f in ("MailBox", "MailBoxStartTls", "MailBoxUnencrypted")),
           "smtplib.SMTP", "smtplib.SMTP_SSL", "imaplib.IMAP4", "imaplib.IMAP4_SSL", "urllib.request.urlopen",
           "http.client.HTTPConnection", "http.client.HTTPSConnection", "socket.create_connection"}


def _no_value(expr: ast.expr | None) -> bool:
    return expr is None or (isinstance(expr, ast.Constant) and expr.value is None)


# Indice del `timeout` tra gli argomenti posizionali (firme di Python 3.14 e imap_tools); negli altri è solo per nome.
TIMEOUT_POSITION = {"smtplib.SMTP": 3, "imaplib.IMAP4": 2, "urllib.request.urlopen": 2, "http.client.HTTPConnection": 2,
                    "socket.create_connection": 1,
                    **{f"imap_tools{m}.{f}": 2 for m in ("", ".mailbox")
                       for f in ("MailBox", "MailBoxStartTls", "MailBoxUnencrypted")}}


def _timeout_missing(call: ast.Call, func: str) -> bool:
    position = TIMEOUT_POSITION.get(func)
    if position is not None:
        if any(isinstance(a, ast.Starred) for a in call.args[:position + 1]):
            return False  # *args: il valore non si vede, come **kwargs
        if len(call.args) > position:
            return _no_value(call.args[position])
    return _no_value(_kw(call, "timeout")) and not _spread(call)


def _network_without_timeout(files: Files) -> tuple[int, list[str]]:
    """Client di rete trovati e quelli senza un `timeout` vero (`timeout=None` è senza limite, come non darlo)."""
    found = [(n, c, f) for n, c, f in _calls(files) if f in NETWORK]
    return len(found), [f"{n}:{c.lineno} {f}" for n, c, f in found if _timeout_missing(c, f)]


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
    assert len(routes) >= 50, "il controllo non trova più le rotte GET"
    assert found == {}, f"rotte GET che scrivono, creano dati o leggono segreti (regole 68 e 110): {found}"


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


def test_20_check_follows_assignment_aliases() -> None:
    code = ("import httpx\nimport requests\nfrom smtplib import SMTP\n"
            "get = httpx.get\nagain = get\nx = requests.get\nS: type = SMTP\n"
            "def f():\n    C = httpx.Client\n    C()\n    a = httpx.get\n"
            "get('u')\nagain('u')\nx('u')\nS('h')\nb = a\nb('u')\n")
    found, missing = _network_without_timeout(_src(code))
    assert (found, len(missing)) == (6, 6)


def test_20_check_ignores_a_local_variable_named_like_a_library() -> None:
    assert _network_without_timeout(_src("requests = {}\nrequests.get(k)\nx = requests.get\nx(k)\n")) == (0, [])


def test_20_check_sees_requests_sessions() -> None:
    code = ("import requests\nrequests.Session().get(u)\ns = requests.Session()\ns.post(u)\n"
            "s.get(u, timeout=5)\nrequests.session().get(u)\nrequests.Client()\n")
    assert _network_without_timeout(_src(code)) == (4, ["finto.py:2 requests.Session().get",
                                                        "finto.py:4 requests.Session().post",
                                                        "finto.py:6 requests.Session().get"])


def test_20_check_follows_a_conditional_alias() -> None:
    code = "import smtplib\nbox = smtplib.SMTP_SSL if ssl else smtplib.SMTP\nbox(h)\n"
    assert _network_without_timeout(_src(code))[0] == 1


def test_20_check_assignment_of_a_result_is_not_an_alias() -> None:
    code = "import httpx\nclient = httpx.Client(timeout=5)\nclient.get('u')\nget = store.get\nget('k')\n"
    assert _network_without_timeout(_src(code)) == (1, [])


def test_20_check_sees_a_positional_timeout() -> None:
    code = ("import smtplib, imaplib, socket, urllib.request, http.client, imap_tools\n"
            "smtplib.SMTP(h, p, n, 10)\nimaplib.IMAP4(h, p, 10)\nsocket.create_connection(a, 10)\n"
            "urllib.request.urlopen(u, None, 10)\nhttp.client.HTTPConnection(h, p, 10)\n"
            "imap_tools.MailBox(h, p, 10)\nimap_tools.MailBoxStartTls(h, p, 10)\nsmtplib.SMTP(*args)\n"
            "smtplib.SMTP(h, p, n, None)\nsmtplib.SMTP_SSL(h, p, n, 10)\nsmtplib.SMTP(h, p)\n")
    assert _network_without_timeout(_src(code)) == (11, ["finto.py:10 smtplib.SMTP", "finto.py:11 smtplib.SMTP_SSL",
                                                         "finto.py:12 smtplib.SMTP"])


def test_69_check_follows_assignment_aliases() -> None:
    code = "import subprocess\nrun = subprocess.run\nrun(a, text=True)\nop = open\nop(p)\n"
    assert _text_subprocesses_without_encoding(_src(code)) == (1, ["finto.py:3"])
    assert _text_files_without_encoding(_src(code)) == (1, ["finto.py:5"])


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


# Errori 386 e 649: in un `except` che prende di tutto (o un errore di libreria) il testo dell'eccezione non entra in
# un messaggio: si usa `core.errors.friendly(exc)`. Le eccezioni del progetto hanno già il testo in italiano.
BROAD = {"Exception", "BaseException", "OSError", "httpx.HTTPError", "httpx.TransportError", "sqlite3.Error",
         "SQLAlchemyError"}
# strumenti tecnici o risposte che tornano al modello, non all'utente
RAW_ALLOWED = {"searchjob/assistant/devmode/run.py", "searchjob/assistant/devmode/worktree.py",
               "searchjob/assistant/tools.py", "searchjob/connectors/mcp_client.py",
               "searchjob/core/dbcheck.py"}  # esito di SQLite per il log e l'avvio


def _is_raw(expr: ast.expr, name: str) -> bool:
    """`exc`, `str(exc)`, `str(exc)[:200]`."""
    if isinstance(expr, ast.Subscript):
        return _is_raw(expr.value, name)
    if isinstance(expr, ast.Call) and _dotted(expr.func) in ("str", "repr") and expr.args:
        return _is_raw(expr.args[0], name)
    return isinstance(expr, ast.Name) and expr.id == name


@cache  # senza, si ripercorre tutto il progetto per ogni file
def _project_errors() -> set[str]:
    """Nomi delle classi di eccezione definite nel progetto: il loro testo arriva all'utente così com'è."""
    return {n.name for _, tree in _trees(APP) for n in ast.walk(tree) if isinstance(n, ast.ClassDef)
            and any(_dotted(b).endswith(("Error", "Exception", "Locked")) for b in n.bases)}


def raw_exception_texts(tree: ast.Module, ours: set[str] | None = None, *, model_filter: bool = False) -> list[int]:
    """Righe in cui il testo grezzo dell'eccezione finisce in un valore (non nel log, non in un nuovo `raise`).
    `model_filter`: non conta il testo passato da `without_exception_names` (testo per il modello, regola 724); per i
    messaggi all'utente (386, 649) quel filtro non basta e resta spento."""
    found: set[int] = set()
    ours = _project_errors() if ours is None else ours
    for handler in (n for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler)):
        kinds = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
        if handler.name is None or not any(k is None or _dotted(k) in BROAD for k in kinds):
            continue
        inside = [n for stmt in handler.body for n in ast.walk(stmt)]
        skip = {id(child) for n in inside
                if (isinstance(n, ast.Raise)
                    and not (isinstance(n.exc, ast.Call) and _dotted(n.exc.func).split(".")[-1] in ours))
                or (isinstance(n, ast.Call) and re.match(r"(log\w*|logging)\.", _dotted(n.func)))
                or (model_filter and isinstance(n, ast.Call) and _dotted(n.func).endswith("without_exception_names"))
                for child in ast.walk(n)}
        for n in (n for n in inside if id(n) not in skip):
            if isinstance(n, ast.FormattedValue) and _is_raw(n.value, handler.name):
                found.add(n.value.lineno)
            elif isinstance(n, ast.Call) and _dotted(n.func) == "str" and _is_raw(n, handler.name):
                found.add(n.lineno)
    return sorted(found)


def test_386_649_user_messages_never_carry_the_raw_exception() -> None:
    bad = [f"{name}:{line}" for name, tree in _trees(APP) if name not in RAW_ALLOWED
           for line in raw_exception_texts(tree)]
    assert bad == [], f"testo grezzo dell'eccezione in un messaggio (regole 386, 649): usa friendly(exc). {bad}"


def test_386_649_check_sees_the_original_messages() -> None:
    wrong = ("try:\n    x()\nexcept Exception as exc:\n    a = f'Backup non riuscito: {exc}'\n"
             "    b = str(exc)[:200]\n")
    right = ("try:\n    x()\nexcept Exception as exc:\n    log.warning(f'guasto {exc}')\n    a = friendly(exc)\n"
             "    raise RuntimeError(str(exc)) from exc\nexcept VaultLocked as exc:\n    b = str(exc)\n")
    assert raw_exception_texts(ast.parse(wrong)) == [4, 5]
    assert raw_exception_texts(ast.parse(right)) == []
    ours = ("try:\n    x()\nexcept Exception as exc:\n    raise SendError(str(exc)[:200]) from None\n"
            "try:\n    x()\nexcept Exception as exc:\n    raise SendError(f'no: {exc}') from None\n")
    assert raw_exception_texts(ast.parse(ours)) == [4, 8]
    model = "try:\n    x()\nexcept Exception as exc:\n    a = f'no: {without_exception_names(str(exc))}'\n"
    assert raw_exception_texts(ast.parse(model)) == [4]  # per l'utente il filtro del modello non basta
    assert raw_exception_texts(ast.parse(model), model_filter=True) == []
    assert "SendError" in _project_errors()


# Errore 1021 (categoria «Date e fusi orari»): un valore senza fuso nel confronto di una query è rifiutato da SQLModel;
# `replace(tzinfo=None)` resta solo dove la data non finisce in una query.
NAIVE_ALLOWED = {"searchjob/documents/pairing.py", "searchjob/jobs/sources/jsonld.py"}


def naive_datetimes(tree: ast.Module) -> list[int]:
    return sorted(n.lineno for n in ast.walk(tree)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "replace"
                  and any(k.arg == "tzinfo" and isinstance(k.value, ast.Constant) and k.value.value is None
                          for k in n.keywords))


def test_1021_dates_keep_their_timezone() -> None:
    bad = [f"{name}:{line}" for name, tree in _trees(APP) if name not in NAIVE_ALLOWED
           for line in naive_datetimes(tree)]
    assert bad == [], f"data senza fuso (regola 1021): passa le date con il fuso UTC. {bad}"


def test_1021_check_sees_the_original_error() -> None:
    assert naive_datetimes(ast.parse("since = now.replace(tzinfo=None)\n")) == [1]
    assert naive_datetimes(ast.parse("a = now.replace(tzinfo=UTC)\nb = now.replace(hour=0)\n")) == []
