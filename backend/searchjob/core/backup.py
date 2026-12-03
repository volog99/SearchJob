"""Backup cifrato di database e file, ripristinabile su un altro PC con la master password."""

import io
import logging
import os
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from searchjob.core.dbcheck import code_head, schema_version, verify_copy
from searchjob.core.startup import RESTORE_SIGNAL
from searchjob.core.vault import decrypt, derive_key, encrypt

MAGIC = b"SJBAK1"
RESTORE_DB = "searchjob.restore.db"
VAULT_KEY_ENTRY = "vault.key.raw"
BEFORE_RESTORE = "_prima-del-ripristino"  # data/backup/<data-ora>_prima-del-ripristino: il database sostituito

log = logging.getLogger(__name__)


class BackupError(Exception):
    pass


def make_backup(data_dir: Path, password: str, vault_key: bytes | None = None) -> bytes:
    """Con `vault_key` il backup porta anche la chiave della cassaforte (cifrata con la password del backup):
    su un altro PC basta quella password (spec 2026-11-12)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        db = data_dir / "searchjob.db"
        if db.exists():
            with tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp) / "searchjob.db"
                src, dst = sqlite3.connect(db), sqlite3.connect(copy)
                with dst:
                    src.backup(dst)  # copia coerente anche con l'app in esecuzione
                src.close()
                dst.close()
                z.write(copy, "searchjob.db")
        if vault_key is not None:
            z.writestr(VAULT_KEY_ENTRY, vault_key)
        files = data_dir / "files"
        for path in sorted(files.rglob("*")) if files.exists() else []:
            if path.is_file():
                z.write(path, f"files/{path.relative_to(files)}")
    salt = os.urandom(16)
    return MAGIC + salt + encrypt(derive_key(password, salt), buf.getvalue())


def restore_backup(blob: bytes, password: str, data_dir: Path) -> None:
    """Estrae i file e prepara il database: viene sostituito al prossimo avvio."""
    if not blob.startswith(MAGIC):
        raise BackupError("File di backup non riconosciuto")
    salt, payload = blob[len(MAGIC):len(MAGIC) + 16], blob[len(MAGIC) + 16:]
    try:
        raw = decrypt(derive_key(password, salt), payload)
    except Exception as exc:
        raise BackupError("Password errata o backup danneggiato") from exc
    data_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if "searchjob.db" in z.namelist():  # prima il database: se è rotto non si estrae nient'altro
            _stage_database(z.read("searchjob.db"), data_dir)
        for name in z.namelist():
            if name == "searchjob.db":
                continue
            if name == VAULT_KEY_ENTRY:
                from searchjob.core.keyguard import save_key

                save_key(z.read(name), data_dir)  # protetta per l'account di questo PC
                continue
            target = (data_dir / name).resolve()
            if data_dir.resolve() not in target.parents:
                raise BackupError("Percorso non valido nel backup")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(name))


def _stage_database(raw: bytes, data_dir: Path) -> None:
    """Come il ripristino dei backup automatici: file temporaneo, verifica, poi il nome definitivo. Una copia a metà
    o rotta non diventa mai il database del prossimo avvio (errore 453)."""
    ready, tmp = data_dir / RESTORE_DB, data_dir / f"{RESTORE_DB}.tmp"
    try:
        tmp.write_bytes(raw)
        problem = verify_copy(tmp)
        if problem is not None:
            log.warning("Database del backup non valido: %s", problem)
            raise BackupError("Il database nel backup è danneggiato")
        for suffix in ("-wal", "-shm"):  # di una preparazione precedente: SQLite li applicherebbe al nuovo
            (data_dir / f"{RESTORE_DB}{suffix}").unlink(missing_ok=True)
        os.replace(tmp, ready)
    finally:
        for leftover in (tmp, data_dir / f"{RESTORE_DB}.tmp-wal", data_dir / f"{RESTORE_DB}.tmp-shm"):
            leftover.unlink(missing_ok=True)


def apply_pending_restore(data_dir: Path) -> bool:
    """All'avvio mette il database preparato al posto di quello attuale. Lo schema lo aggiorna `alembic upgrade`
    di avvia.ps1, che però è già passato: se il database è indietro si chiede un riavvio (errore 451)."""
    pending, db, signal = data_dir / RESTORE_DB, data_dir / "searchjob.db", data_dir / RESTORE_SIGNAL
    if not pending.exists():
        if signal.exists() and schema_version(db) == code_head():
            signal.unlink(missing_ok=True)  # riavvio fatto: lo schema è aggiornato
        return False
    if not _keep_current(data_dir):
        return False
    (data_dir / "searchjob.db-shm").unlink(missing_ok=True)
    pending.replace(db)
    if schema_version(db) != code_head():
        signal.write_text(datetime.now().isoformat(timespec="seconds"), encoding="utf-8")
    return True


def _keep_current(data_dir: Path) -> bool:
    """Sposta il database attuale con il suo -wal (SQLite lo riapplicherebbe al nuovo) in una sola cartella di
    data/backup. Se uno dei due non si sposta, quello già spostato torna al suo posto e il ripristino aspetta il
    prossimo avvio (errore 452)."""
    current = [data_dir / f"searchjob.db{s}" for s in ("", "-wal") if (data_dir / f"searchjob.db{s}").exists()]
    if not current:
        return True
    stem = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")  # ora locale, come setup_env.py
    folder, n = data_dir / "backup" / f"{stem}{BEFORE_RESTORE}", 1
    while folder.exists():
        n += 1
        folder = data_dir / "backup" / f"{stem}{BEFORE_RESTORE}-{n}"
    folder.mkdir(parents=True)
    moved: list[Path] = []
    try:
        for path in current:
            path.replace(folder / path.name)
            moved.append(path)
    except OSError:
        log.exception("Database attuale non spostato: il ripristino si riprova al prossimo avvio")
        for path in reversed(moved):
            (folder / path.name).replace(path)
        folder.rmdir()
        return False
    return True
