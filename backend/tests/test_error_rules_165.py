"""Regola 165 del registro (`docs/ottimizzazione/errori.md`) e le sue ripetizioni 718, 724 e 727: nessun nome di
eccezione verso l'utente, anche quando il testo passa da un ruolo AI.

- 727: i filtri dei testi per l'utente (`clean_message`, `without_exception_names`) si provano su ogni classe di
  eccezione delle librerie che l'app importa davvero e su quelle di Python, non su un elenco scritto a mano: ultima
  riga di un traceback («smtplib.SMTPServerDisconnected: …»), tra parentesi e, per il testo dell'AI, dentro la frase;
- 724: una funzione che chiama `run_role` e porta all'AI testo tecnico (righe del registro da `clean_log_line`,
  traceback, testo grezzo di un'eccezione da un'altra funzione) filtra la risposta con `without_exception_names`;
- 718: il filtro per l'utente (`clean_message`) non sta sulla strada verso un ruolo AI: all'AI serve il testo tecnico.

Limiti: le chiamate si seguono per nome completo, risolvendo gli import del file; i metodi (`self.f`, `obj.f`) non si
seguono. Il testo tecnico (724) si segue anche tra file; `clean_message` (718) solo nello stesso file, perché quasi
ogni azione passa dal registro delle azioni che lo usa. Il dato non si segue: conta che la funzione che chiama
`run_role` arrivi a una sorgente tecnica, non che quel testo finisca proprio nel payload.
"""

import ast
import builtins
import importlib
import re
from collections.abc import Callable, Iterable
from functools import cache

from searchjob.actions.service import clean_message, without_exception_names
from tests.test_error_rules_code import (
    APP,
    _dotted,
    _imports,
    _trees,
    raw_exception_texts,
)

# ---------------------------------------------------------------- 727: i filtri su tutte le eccezioni delle librerie

_CAMEL = re.compile(r"[A-Z][a-z0-9]*[A-Z]\w*")  # almeno due maiuscole: un nome così non è una parola italiana


@cache
def library_exceptions() -> tuple[type[BaseException], ...]:
    """Classi di eccezione pubbliche di Python e delle librerie che `searchjob/` importa (avvisi esclusi)."""
    imported: set[str] = set()
    for _, tree in _trees(APP):
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                imported.add(node.module)
    tops = {"builtins"}
    for name in sorted(n for n in imported if n.split(".")[0] != "searchjob"):
        try:
            importlib.import_module(name)
        except ImportError:  # dipendenza facoltativa non installata (claude_agent_sdk)
            continue
        tops.add(name.split(".")[0])
    seen: set[type] = {BaseException}
    todo: list[type] = [BaseException]
    while todo:
        for sub in type.__subclasses__(todo.pop()):
            if sub not in seen:
                seen.add(sub)
                todo.append(sub)
    return tuple(sorted(
        (c for c in seen if not issubclass(c, Warning) and c.__module__.split(".")[0].lstrip("_") in tops
         and (c.__module__ != "builtins" or getattr(builtins, c.__name__, None) is c)  # pytest finge «builtins»
         and not any(part.startswith("_") for part in c.__qualname__.split("."))),
        key=lambda c: (c.__module__, c.__qualname__)))


def _forms(cls: type[BaseException], *, ai: bool) -> list[str]:
    full = cls.__qualname__ if cls.__module__ == "builtins" else f"{cls.__module__}.{cls.__qualname__}"
    forms = [f"{full}: guasto finto", f"Invio non riuscito ({full})"]
    if ai:  # l'AI riprende il nome anche dentro la frase, con il modulo o da solo; una parola sola non di Python
        # («error», «Empty») si riconosce solo con il modulo davanti, se no toglierebbe parole normali
        forms.append(f"Secondo il registro {full} ha fermato l'invio")
        if _CAMEL.fullmatch(cls.__name__):
            forms.append(f"Secondo il registro {cls.__name__} ha fermato l'invio")
    return forms


def leaked(clean: Callable[[str], str | None], classes: Iterable[type[BaseException]], *, ai: bool) -> list[str]:
    """Le forme in cui il nome della classe resta nel testo filtrato."""
    return [text for cls in classes for text in _forms(cls, ai=ai)
            if re.search(rf"(?<!\w){re.escape(cls.__name__)}(?!\w)", clean(text) or "")]


def test_165_727_user_text_has_no_library_exception_name() -> None:
    classes = library_exceptions()
    assert {"SMTPServerDisconnected", "gaierror", "NoResultFound", "error"} <= {c.__name__ for c in classes}
    found = leaked(clean_message, classes, ai=False)
    assert found == [], f"nomi di eccezioni in un messaggio per l'utente (regole 165 e 727): {found}"


def test_165_727_ai_text_has_no_library_exception_name() -> None:
    found = leaked(without_exception_names, library_exceptions(), ai=True)
    assert found == [], f"nomi di eccezioni nel testo dell'AI per l'utente (regole 165 e 727): {found}"


def test_727_check_sees_the_names_the_old_filter_missed() -> None:
    """Il filtro di D10 prima della revisione (solo i nomi in Error/Exception) e quello di oggi senza i nomi caricati."""
    import imaplib
    import smtplib
    import socket

    old = re.compile(r"(?:[\w.]+\.)?[A-Z]\w*(?:Error|Exception|Locked|Timeout)\b:?")
    found = leaked(lambda t: old.sub("errore", t), [smtplib.SMTPServerDisconnected, smtplib.SMTPRecipientsRefused,
                                                    imaplib.IMAP4.error, socket.gaierror, KeyError], ai=True)
    assert {f.split()[0] for f in found if f.endswith("finto")} == {
        "smtplib.SMTPServerDisconnected:", "smtplib.SMTPRecipientsRefused:", "imaplib.IMAP4.error:",
        "socket.gaierror:"}


# ------------------------------------------------------------ 718 e 724: testo tecnico verso un ruolo AI e risposta

TECHNICAL = {"clean_log_line", "format_exc", "format_exception", "format_exception_only", "format_tb"}
USER_ONLY = {"clean_message"}  # il filtro per l'utente: all'AI toglie il testo tecnico (718)
FILTER = "without_exception_names"


Functions = dict[str, ast.FunctionDef | ast.AsyncFunctionDef]


def _functions(tree: ast.Module) -> Functions:
    return {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)}


def _last(name: str) -> str:
    return name.rsplit(".", 1)[-1]


def _resolver(path: str, tree: ast.Module) -> Callable[[ast.expr], str]:
    """Nome completo della funzione chiamata: `searchjob.actions.service.clean_log_line` per `clean_log_line(…)` dopo
    il suo import, `<modulo>.f` per una funzione dello stesso file; i metodi (`self.f`) restano come sono scritti."""
    module = path.removesuffix(".py").removesuffix("/__init__").replace("/", ".")
    package = module if path.endswith("__init__.py") else module.rpartition(".")[0]
    local, imports = set(_functions(tree)), _imports(tree)

    def full(func: ast.expr) -> str:
        head, dot, rest = _dotted(func).partition(".")
        if not dot and head in local:
            return f"{module}.{head}"
        target = imports.get(head)
        if target is None:
            return head + dot + rest
        if target.startswith("."):  # import relativo
            level = len(target) - len(target.lstrip("."))
            target = f"{package.rsplit('.', level - 1)[0] if level > 1 else package}.{target.lstrip('.')}"
        return target + dot + rest
    return full


def _calls(fn: ast.AST, full: Callable[[ast.expr], str]) -> set[str]:
    """Funzioni chiamate (nome completo), fuori dal log e fuori da un `without_exception_names(…)`."""
    inside = list(ast.walk(fn))
    skip = {id(child) for n in inside if isinstance(n, ast.Call)
            and (re.match(r"(log\w*|logging)\.", _dotted(n.func)) or _dotted(n.func).endswith(FILTER))
            for child in ast.walk(n) if child is not n}
    return {full(n.func) for n in inside if isinstance(n, ast.Call) and id(n) not in skip and _dotted(n.func)}


def _graph(path: str, tree: ast.Module) -> dict[str, tuple[ast.FunctionDef | ast.AsyncFunctionDef, set[str]]]:
    full = _resolver(path, tree)
    return {full(ast.Name(name)): (fn, _calls(fn, full)) for name, fn in _functions(tree).items()}


def raw_functions(files: Iterable[tuple[str, ast.Module]]) -> set[str]:
    """Funzioni (nome completo), in tutti i file, che portano testo tecnico: testo grezzo di un'eccezione (al
    modello, negli strumenti dell'assistente) o una chiamata, anche indiretta e da un altro file, a `TECHNICAL`. Non
    lo portano più quelle che filtrano (`without_exception_names`) o che chiamano l'AI (controllate a parte)."""
    graph: dict[str, set[str]] = {}
    found = set()
    for path, tree in files:
        lines = set(raw_exception_texts(tree, model_filter=True))
        for name, (fn, calls) in _graph(path, tree).items():
            if {FILTER, "run_role"} & {_last(c) for c in calls}:
                continue
            graph[name] = calls
            if any(fn.lineno <= line <= (fn.end_lineno or fn.lineno) for line in lines):
                found.add(name)
    while grown := {name for name, calls in graph.items() if name not in found
                    and (calls & found or any(_last(c) in TECHNICAL for c in calls))}:
        found |= grown
    return found


def ai_flow_problems(tree: ast.Module, raw: set[str], path: str = "searchjob/finto.py") -> list[str]:
    graph = _graph(path, tree)
    problems = []
    for fn, calls in graph.values():
        if "run_role" not in {_last(c) for c in calls}:
            continue
        reached, todo = set(calls), list(calls)
        while todo:
            for callee in graph.get(todo.pop(), (fn, set()))[1] - reached:
                reached.add(callee)
                todo.append(callee)
        last = {_last(c) for c in reached}
        if last & USER_ONLY:
            problems.append(f"{fn.lineno} {fn.name}: clean_message sulla strada verso l'AI (718)")
        if (last & TECHNICAL or reached & raw) and FILTER not in {_last(c) for c in calls}:
            problems.append(f"{fn.lineno} {fn.name}: risposta dell'AI senza without_exception_names (724)")
    return problems


def test_718_724_technical_text_to_ai_and_filtered_answer() -> None:
    files = _trees(APP)
    raw = raw_functions(files)
    bad = [f"{name}:{p}" for name, tree in files for p in ai_flow_problems(tree, raw, name)]
    assert bad == [], f"testo tecnico verso l'AI (regole 718 e 724): {bad}"


_BEFORE_D10 = """
def _log_lines(endpoint):
    return [clean_message(line) for line in read(endpoint)]

def investigate(row):
    return run_role("indagatore", {"registro": _log_lines(row.endpoint)})
"""
_D10_WITHOUT_FILTER = """
def _log_lines(endpoint):
    return [clean_log_line(line) for line in read(endpoint)]

def investigate(row):
    out = run_role("indagatore", {"registro": _log_lines(row.endpoint)})
    return out
"""
_ASSISTANT = """from searchjob.assistant.tools import run_tool
def chat_turn(session):
    out = runner.run_role("assistente", {"risultati": results})
    results.append(run_tool(tool, session))
"""
_TOOL = """
def run_tool(tool):
    try:
        return tool.run()
    except Exception as exc:
        return {"errore": f"strumento non riuscito: {str(exc)[:200]}"}
"""


def test_718_724_check_sees_the_original_shapes() -> None:
    assert ai_flow_problems(ast.parse(_BEFORE_D10), set()) == ["5 investigate: clean_message sulla strada verso "
                                                                "l'AI (718)"]
    assert ai_flow_problems(ast.parse(_D10_WITHOUT_FILTER), set()) == [
        "5 investigate: risposta dell'AI senza without_exception_names (724)"]
    raw = raw_functions([("searchjob/assistant/tools.py", ast.parse(_TOOL))])
    assert raw == {"searchjob.assistant.tools.run_tool"}
    assert ai_flow_problems(ast.parse(_ASSISTANT), raw) == [
        "2 chat_turn: risposta dell'AI senza without_exception_names (724)"]
    # l'aiutante spostato in un altro file (anche dietro un altro aiutante) non aggira il controllo
    helper, caller = _D10_WITHOUT_FILTER.split("def investigate")
    helper += "def lines(endpoint):\n    return _log_lines(endpoint)\n"
    caller = "from searchjob.x.log import lines as _log_lines\ndef investigate" + caller
    raw = raw_functions([("searchjob/x/log.py", ast.parse(helper)), ("searchjob/x/ai.py", ast.parse(caller))])
    assert raw == {"searchjob.x.log._log_lines", "searchjob.x.log.lines"}
    assert ai_flow_problems(ast.parse(caller), raw, "searchjob/x/ai.py") == [
        "2 investigate: risposta dell'AI senza without_exception_names (724)"]
    other = "def lines(x):\n    return x\n"  # falso positivo: stesso nome, un altro modulo senza testo tecnico
    assert raw_functions([("searchjob/y/log.py", ast.parse(other))]) == set()


def test_718_724_check_accepts_the_filtered_shapes() -> None:
    fixed = _D10_WITHOUT_FILTER.replace("    return out", "    out['causa'] = without_exception_names(out['causa'])")
    assert ai_flow_problems(ast.parse(fixed), set()) == []
    tool = _TOOL.replace("{str(exc)[:200]}", "{without_exception_names(str(exc))[:200]}")
    assert raw_functions([("searchjob/assistant/tools.py", ast.parse(tool))]) == set()
    plain = "def score(job):\n    log.info(traceback.format_exc())\n    return run_role('valutatore', {'x': job})\n"
    assert ai_flow_problems(ast.parse(plain), set()) == []  # falso positivo: traceback solo nel log
