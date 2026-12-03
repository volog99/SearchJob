"""Manutenzione del database (spec otto funzioni §2.6): spazio usato, controllo e compattazione, ultimo backup buono.

Lo stato vive in `data/manutenzione.json` e non nel database: si legge anche quando il database è rotto.
"""

import os
import shutil
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from pydantic import BaseModel, ValidationError

from searchjob.core.backup import RESTORE_DB
from searchjob.quicksearch import rebuild_statements

EVERY = timedelta(days=30)
KEEP = 3  # backup della manutenzione tenuti (quelli dell'avvio hanno la loro rotazione in setup_env.py)
STATE_FILE = "manutenzione.json"
SUFFIX = "_manutenzione"

_lock = threading.Lock()  # una manutenzione o una pulizia alla volta


class MaintenanceBusy(RuntimeError):
    """Un controllo o una pulizia sono già in corso."""


class NoGoodBackup(LookupError):
    """Nessun backup supera il controllo."""


@dataclass(frozen=True)
class Locations:
    data_dir: Path
    db_path: Path | None  # None: il database non è un file SQLite (nessun controllo possibile)

    @property
    def files_dir(self) -> Path:
        return self.data_dir / "files"

    @property
    def backup_dir(self) -> Path:
        return self.data_dir / "backup"


def locations() -> Locations:
    """Cartelle vere dell'app, lette al momento (i test le spostano)."""
    from searchjob.core import files
    from searchjob.core.db import engine

    name = engine.url.database
    sqlite_file = engine.url.get_backend_name() == "sqlite" and name and name != ":memory:"
    return Locations(data_dir=files.FILES_DIR.parent, db_path=Path(name) if sqlite_file and name else None)


class Usage(BaseModel):
    database_bytes: int = 0
    files_bytes: int = 0
    backup_bytes: int = 0


class State(BaseModel):
    last_at: datetime | None = None
    ok: bool | None = None  # None: controllo non fatto (database assente o backup non riuscito)
    problem: str | None = None  # esito di quick_check quando non è «ok»
    error: str | None = None
    freed_bytes: int = 0
    backup: str | None = None  # cartella in data/backup


class MaintenanceStatus(Usage, State):
    restore_pending: bool = False  # ripristino pronto: si applica al prossimo avvio


def _db_files(db: Path) -> list[Path]:
    return [db, Path(f"{db}-wal"), Path(f"{db}-shm")]


def _size(path: Path) -> int:
    try:
        if path.is_file():
            return path.stat().st_size
        return sum(p.stat().st_size for p in path.rglob("*") if p.is_file()) if path.is_dir() else 0
    except OSError:
        return 0


def usage(loc: Locations) -> Usage:
    db = sum(_size(p) for p in _db_files(loc.db_path)) if loc.db_path else 0
    return Usage(database_bytes=db, files_bytes=_size(loc.files_dir), backup_bytes=_size(loc.backup_dir))


def read_state(data_dir: Path) -> State:
    try:
        return State.model_validate_json((data_dir / STATE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError, ValidationError):
        return State()


def _write_state(data_dir: Path, state: State) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    tmp = data_dir / f"{STATE_FILE}.tmp"
    tmp.write_text(state.model_dump_json(indent=2), encoding="utf-8")
    os.replace(tmp, data_dir / STATE_FILE)


def status(loc: Locations) -> MaintenanceStatus:
    pending = (loc.data_dir / RESTORE_DB).is_file()
    return MaintenanceStatus(**usage(loc).model_dump(), **read_state(loc.data_dir).model_dump(), restore_pending=pending)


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


def copy_database(src: Path, dst: Path) -> None:
    """Copia coerente con l'API di backup di SQLite (comprende il -wal)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    source, target = _connect(src), sqlite3.connect(dst)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()


def new_backup_dir(loc: Locations, now: datetime, suffix: str) -> Path:
    """Cartella nuova in data/backup con lo stesso formato di setup_env.py (ora locale), più il motivo."""
    stem = now.astimezone().strftime("%Y-%m-%d_%H-%M-%S")
    folder, n = loc.backup_dir / f"{stem}{suffix}", 1
    while folder.exists():
        n += 1
        folder = loc.backup_dir / f"{stem}{suffix}-{n}"
    folder.mkdir(parents=True)
    return folder


def _rotate(loc: Locations, suffix: str) -> None:
    ours = sorted((p for p in loc.backup_dir.glob(f"*{suffix}*") if p.is_dir()), key=lambda p: p.name)
    for old in ours[:-KEEP]:
        shutil.rmtree(old, ignore_errors=True)


def _compact(db: Path) -> None:
    con = _connect(db)
    try:
        con.execute("VACUUM")
        con.execute("PRAGMA optimize")
        # VACUUM può rinumerare i rowid impliciti: l'indice della ricerca veloce (rowid = riga di origine) si rifà
        if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'job_fts'").fetchone():
            con.execute("BEGIN")
            for sql in rebuild_statements():
                con.execute(sql)
            con.execute("COMMIT")
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        con.close()


def check_and_compact(loc: Locations, now: datetime) -> State:
    """Backup, quick_check, poi (solo se sano) VACUUM e optimize. Non solleva: l'esito è nello stato."""
    if not _lock.acquire(blocking=False):
        raise MaintenanceBusy("Manutenzione già in corso")
    try:
        state = _run(loc, now)
    finally:
        _lock.release()
    _write_state(loc.data_dir, state)
    return state


def _run(loc: Locations, now: datetime) -> State:
    db = loc.db_path
    if db is None or not db.is_file():
        return State(last_at=now, error="Database non trovato: nessun controllo fatto")
    before = sum(_size(p) for p in _db_files(db))
    folder: Path | None = None
    try:
        folder = new_backup_dir(loc, now, SUFFIX)
        copy_database(db, folder / db.name)
    except (OSError, sqlite3.Error) as exc:
        error: str | None = f"Backup non riuscito: {exc}"
    else:
        error = None
    problem = quick_check(db)
    state = State(last_at=now, ok=problem is None, problem=problem, error=error,
                  backup=folder.name if folder else None)
    if problem is not None or error is not None:
        return state  # niente VACUUM su un database rotto o senza backup
    try:
        _compact(db)
    except sqlite3.Error as exc:
        return state.model_copy(update={"error": f"Compattazione non riuscita: {exc}"})
    _rotate(loc, SUFFIX)
    return state.model_copy(update={"freed_bytes": max(0, before - sum(_size(p) for p in _db_files(db)))})


def is_due(loc: Locations, now: datetime) -> bool:
    last = read_state(loc.data_dir).last_at
    return last is None or now - last >= EVERY


def last_good_backup(loc: Locations) -> Path | None:
    """Il database più recente in data/backup che supera quick_check (anche i backup dell'avvio)."""
    if not loc.backup_dir.is_dir():
        return None
    for folder in sorted((p for p in loc.backup_dir.iterdir() if p.is_dir()), key=lambda p: p.name, reverse=True):
        candidate = folder / "searchjob.db"
        if quick_check(candidate) is None:
            return candidate
    return None


def restore_last_good(loc: Locations) -> Path:
    """Prepara l'ultimo backup buono: `apply_pending_restore` lo mette al posto del database al prossimo avvio."""
    good = last_good_backup(loc)
    if good is None:
        raise NoGoodBackup("Nessun backup buono da ripristinare")
    copy_database(good, loc.data_dir / RESTORE_DB)
    state = read_state(loc.data_dir)
    _write_state(loc.data_dir, state.model_copy(update={"problem": None, "ok": None}))
    return good.parent

