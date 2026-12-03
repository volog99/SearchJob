"""Controlli su un file SQLite senza l'engine dell'app: integrità, tabelle principali e versione dello schema.

Li usano il ripristino (core/backup.py) e la manutenzione: una copia diventa il database solo se li supera."""

import sqlite3
from functools import cache
from pathlib import Path

MAIN_TABLES = ("alembic_version", "job", "profile")
MIGRATIONS = Path(__file__).resolve().parents[1] / "alembic"


def _connect(db: Path) -> sqlite3.Connection:
    return sqlite3.connect(db, timeout=30, isolation_level=None)


def quick_check(db: Path) -> str | None:
    """None se il database è sano; altrimenti il problema (anche un file che non è un database)."""
    if not db.is_file():
        return "file mancante"
    con = None
    try:
        con = _connect(db)
        rows = [str(r[0]) for r in con.execute("PRAGMA quick_check").fetchmany(5)]
    except sqlite3.Error as exc:
        return str(exc) or exc.__class__.__name__
    finally:
        if con is not None:
            con.close()
    return None if rows == ["ok"] else "; ".join(rows)


def verify_copy(db: Path) -> str | None:
    """None se la copia è un database sano con le tabelle principali (un database vuoto per quick_check è «ok»)."""
    problem = quick_check(db)
    if problem is not None:
        return problem
    con = _connect(db)
    try:
        names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    except sqlite3.Error as exc:
        return str(exc) or exc.__class__.__name__
    finally:
        con.close()
    missing = [t for t in MAIN_TABLES if t not in names]
    return f"tabelle mancanti: {', '.join(missing)}" if missing else None


def schema_version(db: Path) -> str | None:
    """Versione alembic del database; None se manca o non è leggibile."""
    if not db.is_file():
        return None
    con = None
    try:
        con = _connect(db)
        row = con.execute("SELECT version_num FROM alembic_version").fetchone()
    except sqlite3.Error:
        return None
    finally:
        if con is not None:
            con.close()
    return str(row[0]) if row else None


@cache
def code_revisions() -> frozenset[str]:
    """Le versioni dello schema che questo codice conosce (tutte le migrazioni fino all'ultima)."""
    from alembic.script import ScriptDirectory

    return frozenset(s.revision for s in ScriptDirectory(str(MIGRATIONS)).walk_revisions())


@cache
def code_head() -> str | None:
    """L'ultima migrazione del codice: la versione dello schema dopo `alembic upgrade head`."""
    from alembic.script import ScriptDirectory

    return ScriptDirectory(str(MIGRATIONS)).get_current_head()


def schema_problem(db: Path) -> str | None:
    """None se lo schema è uguale o precedente a quello del codice; un backup di una versione più nuova del
    programma non si ripristina (errore 451)."""
    version = schema_version(db)
    if version is None:
        return "versione dello schema non leggibile"
    if version not in code_revisions():
        return f"schema {version} più nuovo del programma"
    return None
