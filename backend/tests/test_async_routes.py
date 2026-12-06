"""Contratto (SE-4): nessuna funzione `async def` del backend fa lavoro sincrono sul database o bloccante.

Una `async def` gira nel ciclo degli eventi: se aspetta il database (lock di un'altra scrittura, fino a
`busy_timeout`) o legge e scrive file, tutto il server resta fermo, anche `/health-check` e le pagine. Le rotte e
le dipendenze che usano la sessione o fanno I/O sono `def` (pool di thread); se servono `await`, il lavoro
sincrono va in `run_in_threadpool` / `anyio.to_thread.run_sync`, passato come funzione e non chiamato.

Dentro una `async def` (senza entrare nelle funzioni annidate, che girano dove le si manda) è vietato:
- un parametro con la sessione del database: annotazione con `Session…` (anche `SessionDep`,
  `Annotated[Session, …]`), `Depends(get_db)` / `Depends(get_session)`, o un alias definito nel backend con uno di
  questi (es. `DbDep = Annotated[…, Depends(get_db)]`);
- chiamare, senza `await`, una funzione del progetto (`from searchjob… import f`, `modulo.f()` di un modulo
  importato dal progetto, anche con la catena intera `searchjob.core.files.f()`): può toccare database, file o
  cassaforte. Le classi (nome con la maiuscola) no;
- metodi della sessione (`session.…()`, `db.…()`) e chiamate bloccanti note: file, zip, sottoprocessi, attese, rete
  sincrona (`httpx.get()`, `requests`, `urllib`).

Limite noto: i metodi chiamati su un oggetto qualsiasi (`profile.save()`, `client.get()` di un `httpx.Client`) non
si riconoscono, perché il tipo dell'oggetto non si conosce dall'AST. Li copre la regola di revisione di SE-4.
"""

import ast
from functools import cache
from pathlib import Path

ROOT = Path(__file__).parents[1] / "searchjob"
SESSION_NAMES = {"session", "db"}
SESSION_MARKS = ("Session", "get_db", "get_session")
BLOCKING_NAMES = {"open", "sleep", "ZipFile", "Popen", "check_output", "copyfile", "rmtree"}
BLOCKING_MODULES = {"time", "subprocess", "zipfile", "shutil", "os", "sqlite3", "tarfile", "tempfile",
                    "httpx", "requests", "urllib"}
BLOCKING_METHODS = {"read_bytes", "write_bytes", "read_text", "write_text", "mkdir", "rmdir", "iterdir", "glob",
                    "rglob", "stat", "exists"}
# eccezioni motivate: file relativo a searchjob/ e nome della funzione
ALLOWED = {
    ("main.py", "lifespan"): "avvio e spegnimento: il server non serve ancora (o non serve più) richieste",
    ("api/deps.py", "_acting_user"): "solo `set_actor` (variabili di contesto: utente e richiesta): asincrona perché "
                                     "il contesto arrivi all'endpoint e al registro del server",
}


def _project_names(tree: ast.Module) -> set[str]:
    """Nomi importati dal progetto (`from searchjob.x import f`, `from searchjob import x`, `import searchjob.x`)."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == "searchjob":
            names |= {a.asname or a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level > 0:  # import relativi: sempre del progetto
            names |= {a.asname or a.name for a in node.names}
        elif isinstance(node, ast.Import):
            names |= {a.asname or a.name.split(".")[0] for a in node.names if a.name.split(".")[0] == "searchjob"}
    return names


def _own_nodes(fn: ast.AsyncFunctionDef) -> list[ast.AST]:
    """Nodi del corpo, senza entrare nelle funzioni annidate e nelle lambda (girano dove le si manda)."""
    nested = ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda
    out: list[ast.AST] = []
    todo: list[ast.AST] = [n for n in fn.body if not isinstance(n, nested)]
    while todo:
        node = todo.pop()
        out.append(node)
        todo += [c for c in ast.iter_child_nodes(node) if not isinstance(c, nested)]
    return out


def _aliases_in(tree: ast.Module) -> set[str]:
    """Alias della sessione definiti nel file (`SessionDep = Annotated[Session, Depends(get_db)]`, `type X = …`)."""
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign | ast.AnnAssign | ast.TypeAlias) and node.value is not None \
                and any(mark in ast.unparse(node.value) for mark in SESSION_MARKS):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target if isinstance(node, ast.AnnAssign)
                                                                         else node.name]
            names |= {t.id for t in targets if isinstance(t, ast.Name)}
    return names


def _trees() -> list[tuple[Path, ast.Module]]:
    """Gli alberi di tutti i file del backend; un file sparito a metà giro (altri test in parallelo) si salta."""
    out: list[tuple[Path, ast.Module]] = []
    for path in sorted(ROOT.rglob("*.py")):
        try:
            out.append((path, ast.parse(path.read_text(encoding="utf-8"))))
        except FileNotFoundError:
            continue
    return out


@cache
def _session_aliases() -> frozenset[str]:
    """Alias della sessione di tutto il backend: un alias definito in un file si usa negli altri."""
    return frozenset().union(*(_aliases_in(tree) for _, tree in _trees()))


def _is_session(source: str, aliases: frozenset[str]) -> bool:
    words = set(source.replace("[", " ").replace("]", " ").replace(",", " ").replace("(", " ").replace(")", " ")
                .replace(".", " ").split())
    return any(mark in source for mark in SESSION_MARKS) or bool(words & aliases)


def _session_param(fn: ast.AsyncFunctionDef, aliases: frozenset[str] = frozenset()) -> str | None:
    args = [*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs]
    defaults = [*fn.args.defaults, *fn.args.kw_defaults]
    for arg in args:
        if arg.annotation is not None and _is_session(ast.unparse(arg.annotation), aliases):
            return f"parametro {arg.arg}: {ast.unparse(arg.annotation)}"
    for default in defaults:
        if default is not None and _is_session(ast.unparse(default), aliases):
            return f"dipendenza {ast.unparse(default)}"
    return None


def _root(node: ast.expr) -> str | None:
    """Nome alla radice di una catena di attributi (`searchjob.core.files` -> `searchjob`)."""
    while isinstance(node, ast.Attribute):
        node = node.value
    return node.id if isinstance(node, ast.Name) else None


def _blocking_call(call: ast.Call, project: set[str]) -> str | None:
    func = call.func
    if isinstance(func, ast.Name):
        if func.id in BLOCKING_NAMES:
            return func.id
        if func.id in project and not func.id[:1].isupper():
            return func.id
    elif isinstance(func, ast.Attribute):
        if func.attr in BLOCKING_METHODS or func.attr in BLOCKING_NAMES:
            return ast.unparse(func)
        root = _root(func.value)
        if root is None or func.attr[:1].isupper() or root[:1].isupper():  # classi: `httpx.AsyncClient()`
            return None
        if root in SESSION_NAMES or root in BLOCKING_MODULES or root in project:
            return ast.unparse(func)
    return None


def offenders() -> dict[tuple[str, str], list[str]]:
    """`async def` che usano la sessione o chiamano lavoro sincrono: (file, funzione) -> motivi con la riga."""
    found: dict[tuple[str, str], list[str]] = {}
    for path, tree in _trees():
        project = _project_names(tree)
        rel = path.relative_to(ROOT).as_posix()
        for fn in ast.walk(tree):
            if not isinstance(fn, ast.AsyncFunctionDef):
                continue
            reasons = []
            if param := _session_param(fn, _session_aliases()):
                reasons.append(f"{fn.lineno}: {param}")
            awaited = {id(n.value) for n in _own_nodes(fn) if isinstance(n, ast.Await)}
            for node in _own_nodes(fn):
                if isinstance(node, ast.Call) and id(node) not in awaited and (what := _blocking_call(node, project)):
                    reasons.append(f"{node.lineno}: {what}()")
            if reasons:
                found[(rel, fn.name)] = sorted(set(reasons), key=lambda r: int(r.split(":")[0]))
    return found


def test_async_functions_never_block_the_event_loop() -> None:
    found = {key: why for key, why in offenders().items() if key not in ALLOWED}
    detail = "\n".join(f"{file} {name}: {'; '.join(why)}" for (file, name), why in found.items())
    assert not found, ("Queste `async def` bloccano il ciclo degli eventi (tutto il server si ferma): rendile `def` "
                       f"o manda il lavoro sincrono in run_in_threadpool.\n{detail}")


def test_allowed_exceptions_are_still_needed() -> None:
    """Un'eccezione che non serve più si toglie: la lista resta minima."""
    stale = set(ALLOWED) - set(offenders())
    assert not stale, f"Eccezioni non più necessarie, da togliere da ALLOWED: {sorted(stale)}"


def test_checker_finds_session_and_blocking_calls() -> None:
    """Il controllo stesso: sessione, funzione del progetto e file in una `async def`; niente falsi positivi
    per `await`, classi e funzioni mandate in un thread."""
    tree = ast.parse(
        "import searchjob.core.files\n"
        "import httpx, requests, urllib.request\n"
        "from searchjob.core.files import save_file\n"
        "from searchjob.models import Message\n"
        "DbDep = Annotated[Any, Depends(get_db)]\n"
        "async def bad(session: SessionDep):\n"
        "    save_file('a', b'')\n"
        "    open('x')\n"
        "    searchjob.core.files.save_file('a', b'')\n"
        "    httpx.get('http://x')\n"
        "    requests.post('http://x')\n"
        "    urllib.request.urlopen('http://x')\n"
        "async def alias(db: DbDep): ...\n"
        "async def other(s=Depends(get_session)): ...\n"
        "async def good(file: UploadFile):\n"
        "    data = await file.read()\n"
        "    def work():\n"
        "        save_file('a', data)\n"
        "    await run_in_threadpool(work)\n"
        "    async with httpx.AsyncClient() as client:\n"
        "        await client.get('http://x')\n"
        "    return Message(message='ok')\n")
    project = _project_names(tree)
    aliases = frozenset(_aliases_in(tree))
    fns = {fn.name: fn for fn in ast.walk(tree) if isinstance(fn, ast.AsyncFunctionDef)}
    assert aliases == {"DbDep"}
    assert all(_session_param(fns[name], aliases) for name in ("bad", "alias", "other"))
    assert not _session_param(fns["good"], aliases)
    bad_calls = [c for c in _own_nodes(fns["bad"]) if isinstance(c, ast.Call) and _blocking_call(c, project)]
    assert len(bad_calls) == 6
    good_awaited = {id(n.value) for n in _own_nodes(fns["good"]) if isinstance(n, ast.Await)}
    assert not [c for c in _own_nodes(fns["good"])
                if isinstance(c, ast.Call) and id(c) not in good_awaited and _blocking_call(c, project)]
