"""Manutenzione del database (spec otto funzioni §2.6): spazio usato, controllo e compattazione, ultimo backup buono.

Lo stato vive in `data/manutenzione.json` e non nel database: si legge anche quando il database è rotto.
"""

import logging
import os
import re
import shutil
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from pydantic import BaseModel, ValidationError
from sqlalchemy.exc import SQLAlchemyError

from searchjob.core import tasks
from searchjob.core.backup import RESTORE_DB
from searchjob.quicksearch import rebuild_statements

EVERY = timedelta(days=30)
KEEP = 3  # backup della manutenzione tenuti (quelli dell'avvio hanno la loro rotazione in setup_env.py)
STATE_FILE = "manutenzione.json"
SUFFIX = "_manutenzione"
MARKER = ".ok"  # scritto solo dopo la verifica della copia: senza, la cartella non è un backup buono
MAIN_TABLES = ("alembic_version", "job", "profile")
STARTUP_NAME = re.compile(r"\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}")  # backup di setup_env.py all'avvio
SEARCH_RUNNING = "È in corso una ricerca: riprova tra poco"

log = logging.getLogger(__name__)

_lock = threading.Lock()  # una manutenzione o una pulizia alla volta


class MaintenanceBusy(RuntimeError):
    """Un controllo o una pulizia sono già in corso."""


class SearchRunning(MaintenanceBusy):
    """Una ricerca sta scrivendo nel database: VACUUM la bloccherebbe."""


class BackupFailed(RuntimeError):
    """La copia non è stata fatta o non supera la verifica."""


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


def backup_database(src: Path, folder: Path) -> None:
    """Copia verificata in `folder`, poi il marcatore. Con qualunque errore la cartella si cancella."""
    try:
        copy_database(src, folder / src.name)
        problem = verify_copy(folder / src.name)
        if problem is not None:
            raise BackupFailed(problem)
        (folder / MARKER).touch()
    except (OSError, sqlite3.Error, BackupFailed):
        shutil.rmtree(folder, ignore_errors=True)
        raise


def _by_age(folders: list[Path]) -> list[Path]:
    """Dal più vecchio al più recente secondo il disco, non il nome (ora locale, ora legale, orologio spostato)."""
    def key(p: Path) -> tuple[float, str]:
        try:
            return p.stat().st_mtime, p.name
        except OSError:
            return 0.0, p.name
    return sorted(folders, key=key)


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
    ours = _by_age([p for p in loc.backup_dir.glob(f"*{suffix}*") if p.is_dir()])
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


def search_running() -> bool:
    try:
        return tasks.running_count("search.run") > 0
    except SQLAlchemyError:  # database illeggibile: lo dirà quick_check, e senza controllo non si compatta
        return False


def check_and_compact(loc: Locations, now: datetime) -> State:
    """Backup, quick_check, poi (solo se sano) VACUUM e optimize. L'esito è nello stato; solleva solo se
    un'altra manutenzione o una ricerca sono in corso (VACUUM bloccherebbe le scritture)."""
    if search_running():
        raise SearchRunning(SEARCH_RUNNING)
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
    error: str | None = None
    try:
        folder = new_backup_dir(loc, now, SUFFIX)
        backup_database(db, folder)
    except (OSError, sqlite3.Error, BackupFailed):
        log.exception("Backup della manutenzione non riuscito")
        folder, error = None, "Backup non riuscito"
    problem = quick_check(db)
    last_at = now if error is None else read_state(loc.data_dir).last_at  # senza backup il mese non è fatto
    state = State(last_at=last_at, ok=problem is None, problem=problem, error=error,
                  backup=folder.name if folder else None)
    if problem is not None or error is not None:
        return state  # niente VACUUM su un database rotto o senza backup
    try:
        _compact(db)
    except sqlite3.Error:
        log.exception("Compattazione non riuscita")
        return state.model_copy(update={"error": "Compattazione non riuscita"})
    _rotate(loc, SUFFIX)
    return state.model_copy(update={"freed_bytes": max(0, before - sum(_size(p) for p in _db_files(db)))})


def is_due(loc: Locations, now: datetime) -> bool:
    last = read_state(loc.data_dir).last_at
    return last is None or now - last >= EVERY


def _candidate(folder: Path) -> bool:
    """Backup nostri solo con il marcatore; quelli dell'avvio (setup_env.py) non lo hanno e valgono se la copia
    è sana. Le altre cartelle (es. la copia fatta prima di un ripristino) non si propongono."""
    return (folder / MARKER).is_file() or STARTUP_NAME.fullmatch(folder.name) is not None


def last_good_backup(loc: Locations) -> Path | None:
    """Il backup più recente che supera la verifica: quick_check e tabelle principali."""
    if not loc.backup_dir.is_dir():
        return None
    for folder in reversed(_by_age([p for p in loc.backup_dir.iterdir() if p.is_dir() and _candidate(p)])):
        candidate = folder / "searchjob.db"
        if verify_copy(candidate) is None:
            return candidate
    return None


def restore_last_good(loc: Locations) -> Path:
    """Prepara l'ultimo backup buono: `apply_pending_restore` lo mette al posto del database al prossimo avvio."""
    good = last_good_backup(loc)
    if good is None:
        raise NoGoodBackup("Nessun backup buono da ripristinare")
    ready, tmp = loc.data_dir / RESTORE_DB, loc.data_dir / f"{RESTORE_DB}.tmp"
    try:  # una copia a metà non deve mai diventare il database del prossimo avvio
        copy_database(good, tmp)
        problem = verify_copy(tmp)
        if problem is not None:
            raise BackupFailed(problem)
        os.replace(tmp, ready)
    finally:
        tmp.unlink(missing_ok=True)
    state = read_state(loc.data_dir)
    _write_state(loc.data_dir, state.model_copy(update={"problem": None, "ok": None}))
    return good.parent

