"""Contratti dal registro degli errori (`docs/ottimizzazione/errori.md`) su schema, modelli, migrazioni e dati: il
numero nel nome del test è quello della regola nel registro.

- 4: una migrazione non crea chiavi esterne senza nome né colonne NOT NULL senza `server_default`;
- 25: un indice unico su una tabella già piena si crea dopo aver tolto i doppioni;
- 53, 88, 188: due modelli con lo stesso nome finiscono nel client generato con il percorso del modulo davanti;
- 72, 91, 297: ogni processo di pytest ha il suo database, fuori dal repo;
- 267: un campo che il modello non ha si perde in silenzio (`extra="ignore"`);
- 302: Alembic eseguito nel processo non spegne i log di chi lo chiama;
- 384: una colonna `job_id` senza chiave esterna va guardata dalla pulizia degli annunci;
- 401: ogni colonna di un contatto è considerata quando due contatti si uniscono;
- 628: ogni rotta che riceve un file ha un test HTTP.

Limiti: 25 vede se la migrazione cancella qualcosa, non se la cancellazione è giusta; 267 guarda le chiamate scritte
con il nome della classe (non `**dati`); 628 guarda che esista una chiamata `post` con quell'indirizzo.
"""

import ast
import dataclasses
import importlib
import inspect
import pkgutil
import re
from functools import cache
from pathlib import Path

from pydantic import BaseModel
from sqlmodel import SQLModel

import searchjob
from searchjob.contacts import service as contacts
from searchjob.contacts.models import Contact
from searchjob.core.config import settings
from searchjob.maintenance import cleanup

BACKEND = Path(__file__).parents[1]
REPO = BACKEND.parent
APP = BACKEND / "searchjob"
VERSIONS = APP / "alembic" / "versions"


def _parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"))


def _name(node: ast.Call) -> str:
    return getattr(node.func, "attr", getattr(node.func, "id", ""))


def _value(call: ast.Call, name: str) -> object:
    return next((getattr(k.value, "value", k.value) for k in call.keywords if k.arg == name), None)


def _calls(node: ast.AST) -> list[ast.Call]:
    return [n for n in ast.walk(node) if isinstance(n, ast.Call)]


# --- migrazioni ---

def unnamed_or_undefaulted(tree: ast.Module) -> list[int]:
    bad = []
    for call in _calls(tree):
        if _name(call) == "create_foreign_key":
            first = call.args[0] if call.args else None
            if first is None or (isinstance(first, ast.Constant) and first.value is None):
                bad.append(call.lineno)
        if _name(call) == "add_column":
            for column in (c for c in _calls(call) if _name(c) == "Column"):
                no_default = _value(column, "nullable") is False and _value(column, "server_default") is None
                inline_fk = any(isinstance(a, ast.Call) and _name(a) == "ForeignKey" and _value(a, "name") is None
                                for a in column.args)
                if no_default or inline_fk:
                    bad.append(call.lineno)
    return bad


# ricreano l'indice `uq_source_default_kind` con una condizione che copre solo righe nuove (fonti appena introdotte)
UNIQUE_WITHOUT_CLEANUP = {"0040_fonti_concorsi.py", "0041_fonte_agenzie.py"}


def _text_of(node: ast.AST) -> str:
    return " ".join(n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str))


def unique_without_cleanup(tree: ast.Module) -> list[int]:
    """Righe che creano un indice unico su una tabella già esistente senza un `op.execute("DELETE FROM <tabella>…")`."""
    upgrade = next((f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "upgrade"), None)
    if upgrade is None:
        return []
    new = {_text_of(c.args[0]) for c in _calls(upgrade) if _name(c) == "create_table"}
    deleted = " ".join(_text_of(c) for c in _calls(upgrade) if ast.unparse(c.func) == "op.execute")
    batch = {id(c): _text_of(item.context_expr.args[0])
             for block in ast.walk(upgrade) if isinstance(block, ast.With)
             for item in block.items
             if isinstance(item.context_expr, ast.Call) and _name(item.context_expr) == "batch_alter_table"
             for c in _calls(block)}
    bad = []
    for call in _calls(upgrade):
        if not (_name(call) == "create_unique_constraint"
                or (_name(call) == "create_index" and _value(call, "unique") is True)):
            continue
        table = batch.get(id(call)) or (_text_of(call.args[1]) if len(call.args) > 1 else "")
        if table not in new and not re.search(rf"(?i)\bdelete\s+from\s+\W?{re.escape(table)}\b", deleted):
            bad.append(call.lineno)
    return bad


def test_4_migrations_name_foreign_keys_and_default_not_null_columns() -> None:
    files = sorted(VERSIONS.glob("*.py"))
    assert len(files) >= 90, "il controllo non trova più le migrazioni"
    bad = [f"{p.name}:{line}" for p in files for line in unnamed_or_undefaulted(_parse(p))]
    assert bad == [], f"chiave esterna senza nome o NOT NULL senza server_default (regola 4): {bad}"


def test_4_check_sees_the_original_errors() -> None:
    code = ("def upgrade():\n    op.create_foreign_key(None, 'a', 'b', ['x'], ['id'])\n"
            "    op.add_column('a', sa.Column('y', sa.Integer(), nullable=False))\n"
            "    op.add_column('a', sa.Column('z', sa.Integer(), nullable=False, server_default='0'))\n"
            "    op.create_foreign_key('fk_a_b', 'a', 'b', ['x'], ['id'])\n")
    assert unnamed_or_undefaulted(ast.parse(code)) == [2, 3]


def test_25_unique_indexes_on_old_tables_remove_duplicates_first() -> None:
    bad = [f"{p.name}:{line}" for p in sorted(VERSIONS.glob("*.py")) if p.name not in UNIQUE_WITHOUT_CLEANUP
           for line in unique_without_cleanup(_parse(p))]
    assert bad == [], f"indice unico su dati esistenti senza togliere i doppioni (regola 25): {bad}"


def test_25_check_sees_the_original_error() -> None:
    wrong = "def upgrade():\n    op.create_index('uq', 'source', ['kind'], unique=True)\n"
    fixed = "def upgrade():\n    op.execute('DELETE FROM source WHERE 0')\n" + wrong.split("\n", 1)[1]
    new = "def upgrade():\n    op.create_table('source')\n    op.create_index('uq', 'source', ['kind'], unique=True)\n"
    assert unique_without_cleanup(ast.parse(wrong)) == [2]
    assert unique_without_cleanup(ast.parse(fixed)) == []
    assert unique_without_cleanup(ast.parse(new)) == []
    create = "    op.create_index('uq', 'source', ['kind'], unique=True)\n"
    other = "def upgrade():\n    op.execute('DELETE FROM job WHERE 0')\n" + create
    word = "def upgrade():\n    op.drop_column('source', 'deleted_at')\n" + create
    assert unique_without_cleanup(ast.parse(other)) == [3]
    assert unique_without_cleanup(ast.parse(word)) == [3]
    batch = ("def upgrade():\n    op.execute(sa.text('delete from source where 0'))\n"
             "    with op.batch_alter_table('{}') as batch_op:\n"
             "        batch_op.create_unique_constraint('uq', ['kind'])\n")
    assert unique_without_cleanup(ast.parse(batch.format("source"))) == []
    assert unique_without_cleanup(ast.parse(batch.format("job"))) == [4]


def test_302_alembic_keeps_the_loggers_of_the_caller() -> None:
    calls = [c for c in _calls(_parse(APP / "alembic" / "env.py")) if _name(c) == "fileConfig"]
    assert calls, "il controllo non trova più fileConfig"
    assert all(_value(c, "disable_existing_loggers") is False for c in calls), "regola 302"


# --- modelli ---

# doppione già presente quando è nato il controllo: non se ne aggiungono altri
KNOWN_DUPLICATES = {"StatusIn"}


def prefixed_types(types: str) -> set[str]:
    """Nomi che il generatore ha dovuto allungare col percorso del modulo perché due modelli si chiamano uguale."""
    return {m.rsplit("__", 1)[1] for m in re.findall(r"\bsearchjob__\w+", types)}


def test_53_88_188_generated_client_has_no_clashing_model_names() -> None:
    types = (REPO / "frontend" / "src" / "client" / "types.gen.ts").read_text(encoding="utf-8")
    assert "export type " in types
    assert prefixed_types(types) - KNOWN_DUPLICATES == set(), "due modelli con lo stesso nome (regole 53, 88, 188)"
    assert prefixed_types("export type searchjob__catalog__models__Proposal = {}") == {"Proposal"}


# nomi già ripetuti quando è nato il controllo (07/12/2026): l'elenco si accorcia soltanto
KNOWN_CLASS_NAMES = {"Answer", "ContactIn", "EnabledIn", "Evidence", "LinkedInConnection", "Review", "Source",
                     "StatusIn", "Suggestion", "Usage", "_Closed"}


def reused_model_names(classes: list[tuple[str, str, bool]]) -> set[str]:
    """Da (nome, modulo, è un modello): nomi di un modello usati anche da un'altra classe."""
    modules: dict[str, set[str]] = {}
    for name, module, _ in classes:
        modules.setdefault(name, set()).add(module)
    return {name for name, _, is_model in classes if is_model and len(modules[name]) > 1}


def _classes() -> list[tuple[str, str, bool]]:
    found = []
    for info in pkgutil.walk_packages(searchjob.__path__, "searchjob."):
        if ".alembic" in info.name or info.name.endswith("__main__") or info.name == "searchjob.initial_data":
            continue
        for _, cls in inspect.getmembers(importlib.import_module(info.name), inspect.isclass):
            if cls.__module__ == info.name:  # conta il nome della classe, non un alias come `Estimate = InquiryEstimate`
                found.append((cls.__name__, info.name, issubclass(cls, BaseModel)))
    return found


def test_53_979_a_new_model_does_not_reuse_a_class_name() -> None:
    """Il controllo sul client generato vede la collisione solo dopo la rotta e `client.sh`: qui già dal contratto."""
    assert reused_model_names(_classes()) - KNOWN_CLASS_NAMES == set(), "nome di modello già usato (regole 53, 979)"


def test_53_979_check_sees_the_original_error() -> None:
    original = [("Estimate", "ai.estimate", False), ("Estimate", "inquiry.types", True)]
    assert reused_model_names(original) == {"Estimate"}
    assert reused_model_names([("Usage", "a", False), ("Usage", "b", False), ("InquiryEstimate", "c", True)]) == set()


@cache
def _models() -> dict[str, set[str] | None]:
    """Nome di ogni modello del progetto → campi ammessi (`None`: accetta anche campi in più).

    Ci sono anche le voci `modulo.Nome` (re-export compresi), per distinguere le classi omonime."""
    found: dict[str, set[str] | None] = {}
    plain: dict[str, set[str]] = {}  # dataclass omonime: un campo in più lì dà `TypeError`, non si perde
    seen: dict[str, type] = {}  # `modulo.Nome` → classe a cui punta
    for info in pkgutil.walk_packages(searchjob.__path__, "searchjob."):
        if ".alembic" in info.name or info.name.endswith("__main__") or info.name == "searchjob.initial_data":
            continue
        module = importlib.import_module(info.name)
        for name, cls in inspect.getmembers(module, inspect.isclass):
            seen[f"{info.name}.{name}"] = cls
            if cls.__module__ == info.name and dataclasses.is_dataclass(cls) and not issubclass(cls, BaseModel):
                plain.setdefault(name, set()).update(f.name for f in dataclasses.fields(cls))
            if not (cls.__module__ == info.name and issubclass(cls, BaseModel)):
                continue
            fields = _own_fields(cls)
            if fields is None or (name in found and found[name] is None):
                found[name] = None
            else:
                found[name] = fields | (found.get(name) or set())
    merged = {name: None if fields is None else fields | plain.get(name, set()) for name, fields in found.items()}
    for path, cls in seen.items():
        if cls.__name__ not in found or not cls.__module__.startswith("searchjob."):
            continue
        if issubclass(cls, BaseModel):
            merged[path] = _own_fields(cls)
        elif dataclasses.is_dataclass(cls):
            merged[path] = {f.name for f in dataclasses.fields(cls)}
    return merged


def _own_fields(cls: type[BaseModel]) -> set[str] | None:
    if cls.model_config.get("extra") == "allow" or "__init__" in vars(cls):
        return None
    return {*cls.model_fields, *(f.alias for f in cls.model_fields.values() if f.alias),
            *getattr(cls, "__sqlmodel_relationships__", {})}


def unknown_fields(tree: ast.Module, models: dict[str, set[str] | None], module: str = "") -> list[str]:
    # quale classe è: l'import del file chiamante (o la definizione nel file); senza, vale l'unione per nome
    origin = {n.name: f"{module}.{n.name}" for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    origin |= {a.asname or a.name: f"{n.module}.{a.name}" for n in ast.walk(tree)
               if isinstance(n, ast.ImportFrom) for a in n.names}
    bad = []
    for c in _calls(tree):
        if not isinstance(c.func, ast.Name):
            continue
        path = origin.get(c.func.id, "")
        allowed = models[path] if path in models else models.get(c.func.id)
        if allowed is not None:
            bad += [f"{c.lineno} {c.func.id}.{k.arg}" for k in c.keywords
                    if k.arg is not None and k.arg not in allowed]
    return bad


def test_267_models_receive_only_their_own_fields() -> None:
    models = _models()
    assert "JobPosting" in models or "RawJob" in models
    bad = [f"{p.relative_to(BACKEND).as_posix()}:{found}" for p in sorted(APP.rglob("*.py"))
           if "alembic" not in p.parts
           for found in unknown_fields(_parse(p), models, ".".join(p.relative_to(BACKEND).with_suffix("").parts))]
    assert bad == [], f"campo che il modello non ha, perso in silenzio (regola 267): {bad}"


def test_267_check_sees_the_original_error() -> None:
    models: dict[str, set[str] | None] = {"JobPosting": {"title"}, "Free": None}
    code = "JobPosting(title='x', remote=True)\nFree(a=1)\nJobPosting(**d)\nother(remote=True)\n"
    assert unknown_fields(ast.parse(code), models) == ["1 JobPosting.remote"]
    # due classi omonime: decide l'import del file chiamante, non l'unione dei campi
    twins: dict[str, set[str] | None] = {"Evidence": {"url", "email"}, "a.types.Evidence": {"url"},
                                         "b.outcome.Evidence": {"email"}}
    call = "from {} import Evidence\nEvidence(email=x)\n"
    assert unknown_fields(ast.parse(call.format("a.types")), twins) == ["2 Evidence.email"]
    assert unknown_fields(ast.parse(call.format("b.outcome")), twins) == []
    alias = "from a.types import Evidence as Proof\nProof(email=x)\n"
    assert unknown_fields(ast.parse(alias), twins) == ["2 Proof.email"]
    local = "class Evidence: ...\nEvidence(email=x)\n"
    assert unknown_fields(ast.parse(local), twins, "a.types") == ["2 Evidence.email"]
    real = ast.parse("from searchjob.inquiry.types import Evidence\nEvidence(email=x)\n")
    assert unknown_fields(real, _models()) == ["2 Evidence.email"]


def loose_job_columns(cleanup_source: str) -> list[str]:
    _models()  # tutti i modelli importati: metadata completo
    return sorted(f"{t.name}.{c.name}" for t in SQLModel.metadata.tables.values() for c in t.columns
                  if c.name.endswith("job_id") and not c.foreign_keys and not re.search(rf"\b{t.name}\b", cleanup_source))


def test_384_cleanup_looks_at_job_columns_without_foreign_key() -> None:
    source = inspect.getsource(cleanup)
    assert loose_job_columns(source) == [], "colonna job_id senza chiave esterna ignorata dalla pulizia (regola 384)"
    original = source.replace("generated_cv", "altro")  # l'errore com'era: la pulizia non guardava i CV generati
    assert any(c.startswith("generated_cv.") for c in loose_job_columns(original))


# identità della riga, o colonne che `merge` ricalcola senza copiarle
NOT_COPIED = {"id", "profile_id", "created_at"}


def columns_merge_forgets(source: str, fields: tuple[str, ...]) -> set[str]:
    named = set(fields)
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute):
            named.add(node.attr)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            named.add(node.value)
    return set(Contact.model_fields) - named - NOT_COPIED


def test_401_merging_contacts_considers_every_column() -> None:
    source = inspect.getsource(contacts.merge)
    forgotten = columns_merge_forgets(source, contacts.FIELDS)
    assert forgotten == set(), f"colonne del contatto che l'unione non considera (regola 401): {forgotten}"
    original = source.replace('"tie_strength", "recontact_weeks"', "")
    assert {"tie_strength", "recontact_weeks"} <= columns_merge_forgets(original, contacts.FIELDS)


# --- rotte con un file ---

def upload_routes(tree: ast.Module) -> list[str]:
    """Indirizzi (senza prefisso del router) delle rotte che ricevono un `UploadFile`."""
    out = []
    for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)):
        if not any(a.annotation and "UploadFile" in ast.unparse(a.annotation) for a in fn.args.args):
            continue
        prefix = next((str(_value(c, "prefix")) for c in _calls(tree)
                       if _name(c) == "APIRouter" and _value(c, "prefix")), "")
        for d in fn.decorator_list:
            if isinstance(d, ast.Call) and _name(d) in ("post", "put") and d.args:
                out.append(prefix + str(getattr(d.args[0], "value", "")))
    return out


def has_http_test(route: str, files: list[str]) -> bool:
    """Un file di test che manda file (`files=`) e scrive un indirizzo che finisce come la rotta."""
    # l'ultimo pezzo fisso: con la rotta che finisce con un parametro è quello che lo precede
    fixed = [part for part in re.split(r"\{[^}]*\}", route) if part.strip("/")]
    if not fixed:
        return False
    tail = re.escape(fixed[-1])
    # `files=` e l'indirizzo devono stare nello stesso test (regola 776), non in due punti del file
    chunks = [c for text in files for c in re.split(r"(?m)^(?=(?:async )?def )", text)]
    return any("files=" in c and re.search(rf"{tail}(['\"?]|\{{)", c) for c in chunks)


def test_628_every_upload_route_has_an_http_test() -> None:
    routes = [r for p in sorted(APP.rglob("*.py")) if "alembic" not in p.parts for r in upload_routes(_parse(p))]
    assert len(routes) >= 5, "il controllo non trova più le rotte che ricevono file"
    tests = [p.read_text(encoding="utf-8") for p in sorted((BACKEND / "tests").rglob("test_*.py"))
             if p != Path(__file__)]
    missing = [r for r in routes if not has_http_test(r, tests)]
    assert missing == [], f"rotte che ricevono un file senza test HTTP (regola 628): {missing}"


def test_628_check_never_passes_on_an_empty_tail() -> None:
    other = ['client.post(f"{API}/other", files=data)\nx = f"{pid}"']
    assert not has_http_test("/{item_id}", other)
    assert not has_http_test("/photos/{item_id}", other)
    assert has_http_test("/photos/{item_id}", ['client.put(f"{API}/photos/{pid}", files=data)'])


def test_628_check_sees_the_original_error() -> None:
    only_function = ['restore_backup(raw, "x")\nclient.get(f"{API}/backup/restore")']
    assert not has_http_test("/backup/restore", only_function)
    assert has_http_test("/backup/restore", ['url = f"{API}/backup/restore"\nclient.post(url, files=data)'])


def test_776_the_file_and_the_route_must_be_in_the_same_test() -> None:
    """Rotte nuove (collaudo F2): `files=` in un test e l'indirizzo in un altro non è una prova della rotta."""
    apart = ['def test_a():\n    client.post(f"{API}/other", files=data)\n\n'
             'def test_b():\n    client.get(f"{API}/collaudo/screenshot")\n']
    assert not has_http_test("/collaudo/screenshot", apart)
    together = ['def test_a():\n    client.post(f"{API}/collaudo/screenshot", files=data)\n\n'
                'def test_b():\n    pass\n']
    assert has_http_test("/collaudo/screenshot", together)


# --- database dei test ---

def test_72_91_297_the_test_database_is_private_to_the_process() -> None:
    url = str(settings.DATABASE_URL)
    folder = Path(url.removeprefix("sqlite:///")).resolve().parent
    assert folder.name.startswith("searchjob-test-"), url
    assert REPO.resolve() not in folder.parents, "il database dei test non sta nel repo (regole 72, 91, 297)"
