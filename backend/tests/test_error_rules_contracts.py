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


def unique_without_cleanup(tree: ast.Module) -> list[int]:
    upgrade = next((f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "upgrade"), None)
    if upgrade is None or "delete" in ast.unparse(upgrade).lower().replace("ondelete", ""):
        return []
    new = {c.args[0].value for c in _calls(upgrade) if _name(c) == "create_table" and isinstance(c.args[0], ast.Constant)}
    constants = {n.value for n in ast.walk(upgrade) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    return [c.lineno for c in _calls(upgrade)
            if (_name(c) == "create_unique_constraint" or (_name(c) == "create_index" and _value(c, "unique") is True))
            and not new & constants]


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


@cache
def _models() -> dict[str, set[str] | None]:
    """Nome di ogni modello del progetto → campi ammessi (`None`: accetta anche campi in più)."""
    found: dict[str, set[str] | None] = {}
    for info in pkgutil.walk_packages(searchjob.__path__, "searchjob."):
        if ".alembic" in info.name or info.name.endswith("__main__") or info.name == "searchjob.initial_data":
            continue
        module = importlib.import_module(info.name)
        for name, cls in inspect.getmembers(module, inspect.isclass):
            if not (cls.__module__ == info.name and issubclass(cls, BaseModel)):
                continue
            fields = {*cls.model_fields, *(f.alias for f in cls.model_fields.values() if f.alias),
                      *getattr(cls, "__sqlmodel_relationships__", {})}
            open_ = cls.model_config.get("extra") == "allow" or "__init__" in vars(cls)
            if open_ or (name in found and found[name] is None):
                found[name] = None
            else:
                found[name] = fields | (found.get(name) or set())
    return found


def unknown_fields(tree: ast.Module, models: dict[str, set[str] | None]) -> list[str]:
    return [f"{c.lineno} {c.func.id}.{k.arg}" for c in _calls(tree) if isinstance(c.func, ast.Name)
            and (allowed := models.get(c.func.id)) is not None
            for k in c.keywords if k.arg is not None and k.arg not in allowed]


def test_267_models_receive_only_their_own_fields() -> None:
    models = _models()
    assert "JobPosting" in models or "RawJob" in models
    bad = [f"{p.relative_to(BACKEND).as_posix()}:{found}" for p in sorted(APP.rglob("*.py"))
           if "alembic" not in p.parts for found in unknown_fields(_parse(p), models)]
    assert bad == [], f"campo che il modello non ha, perso in silenzio (regola 267): {bad}"


def test_267_check_sees_the_original_error() -> None:
    models: dict[str, set[str] | None] = {"JobPosting": {"title"}, "Free": None}
    code = "JobPosting(title='x', remote=True)\nFree(a=1)\nJobPosting(**d)\nother(remote=True)\n"
    assert unknown_fields(ast.parse(code), models) == ["1 JobPosting.remote"]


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
    tail = re.escape(route.rsplit("}", 1)[-1])
    return any("files=" in text and re.search(rf"{tail}(['\"?]|\{{)", text) for text in files)


def test_628_every_upload_route_has_an_http_test() -> None:
    routes = [r for p in sorted(APP.rglob("*.py")) if "alembic" not in p.parts for r in upload_routes(_parse(p))]
    assert len(routes) >= 5, "il controllo non trova più le rotte che ricevono file"
    tests = [p.read_text(encoding="utf-8") for p in sorted((BACKEND / "tests").rglob("test_*.py"))
             if p != Path(__file__)]
    missing = [r for r in routes if not has_http_test(r, tests)]
    assert missing == [], f"rotte che ricevono un file senza test HTTP (regola 628): {missing}"


def test_628_check_sees_the_original_error() -> None:
    only_function = ['restore_backup(raw, "x")\nclient.get(f"{API}/backup/restore")']
    assert not has_http_test("/backup/restore", only_function)
    assert has_http_test("/backup/restore", ['url = f"{API}/backup/restore"\nclient.post(url, files=data)'])


# --- database dei test ---

def test_72_91_297_the_test_database_is_private_to_the_process() -> None:
    url = str(settings.DATABASE_URL)
    folder = Path(url.removeprefix("sqlite:///")).resolve().parent
    assert folder.name.startswith("searchjob-test-"), url
    assert REPO.resolve() not in folder.parents, "il database dei test non sta nel repo (regole 72, 91, 297)"
