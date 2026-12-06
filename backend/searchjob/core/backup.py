"""Backup cifrato di database e file, ripristinabile su un altro PC con la master password."""

import io
import logging
import os
import shutil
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
KEYS_KEY_ENTRY = "keys.key.raw"  # chiave del livello delle chiavi: solo dentro l'archivio cifrato con la password
VAULT_KEY_FILE, KEYS_KEY_FILE = "vault.key", "keys.key"  # come in `keyguard`
RESTORE_KEY_SUFFIX = ".restore"
BEFORE_RESTORE = "_prima-del-ripristino"  # data/backup/<data-ora>_prima-del-ripristino: il database sostituito

log = logging.getLogger(__name__)


class BackupError(Exception):
    pass


def make_backup(data_dir: Path, password: str, vault_key: bytes | None = None,
                keys_key: bytes | None = None) -> bytes:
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
        if keys_key is not None:
            z.writestr(KEYS_KEY_ENTRY, keys_key)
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
    from searchjob.core.keyguard import save_key

    data_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        staged_db = "searchjob.db" in z.namelist()
        if staged_db:  # prima il database: se è rotto non si estrae nient'altro
            _stage_database(z.read("searchjob.db"), data_dir)
        for name in z.namelist():
            if name == "searchjob.db":
                continue
            if name == VAULT_KEY_ENTRY:
                save_key(z.read(name), data_dir, _pending(VAULT_KEY_FILE, staged_db))  # protetta per questo account
                continue
            if name == KEYS_KEY_ENTRY:
                save_key(z.read(name), data_dir, _pending(KEYS_KEY_FILE, staged_db))
                continue
            target = (data_dir / name).resolve()
            if data_dir.resolve() not in target.parents:
                raise BackupError("Percorso non valido nel backup")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(name))


def _pending(name: str, staged_db: bool) -> str:
    """Le chiavi del backup vanno con il loro database: finché questo non è al suo posto restano da parte
    (`<nome>.restore`), così tornando al database di prima le sue chiavi si aprono ancora."""
    return f"{name}{RESTORE_KEY_SUFFIX}" if staged_db else name


def _promote_keys(data_dir: Path, kept: Path | None) -> None:
    """Dopo la sostituzione del database: le chiavi in attesa prendono il posto delle attuali (copiate in `kept`)."""
    for name in (VAULT_KEY_FILE, KEYS_KEY_FILE):
        pending, current = data_dir / f"{name}{RESTORE_KEY_SUFFIX}", data_dir / name
        if not pending.exists():
            continue
        if kept is not None and current.exists():
            shutil.copy2(current, kept / name)
        pending.replace(current)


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
    try:
        kept = _keep_current(data_dir)
    except OSError:
        return False
    try:
        (data_dir / "searchjob.db-shm").unlink(missing_ok=True)
        pending.replace(db)
        _promote_keys(data_dir, kept)
    except OSError:  # errore 456: il database attuale torna al suo posto, il ripristino aspetta il prossimo avvio
        log.exception("Database ripristinato non messo al suo posto: il ripristino si riprova al prossimo avvio")
        if kept is not None:
            _put_back(kept, data_dir)
        return False
    if schema_version(db) != code_head():
        _ask_restart(data_dir)
    else:
        signal.unlink(missing_ok=True)  # chiesto da un ritorno indietro fallito (errore 455): ora è completo
    return True


def _keep_current(data_dir: Path) -> Path | None:
    """Sposta il database attuale con il suo -wal (SQLite lo riapplicherebbe al nuovo) in una sola cartella di
    data/backup e la restituisce (None se non c'era nulla). Se uno dei due non si sposta, quello già spostato torna
    al suo posto, il ripristino aspetta il prossimo avvio (errore 452) e l'OSError risale."""
    current = [data_dir / f"searchjob.db{s}" for s in ("", "-wal") if (data_dir / f"searchjob.db{s}").exists()]
    if not current:
        return None
    stem = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")  # noqa: DTZ005 - ora locale nel nome, come setup_env.py
    folder, n = data_dir / "backup" / f"{stem}{BEFORE_RESTORE}", 1
    while folder.exists():
        n += 1
        folder = data_dir / "backup" / f"{stem}{BEFORE_RESTORE}-{n}"
    folder.mkdir(parents=True)
    moved: list[Path] = []
    try:
        for path in current:
            path.replace(folder / path.name)
            moved.append(folder / path.name)
    except OSError:
        log.exception("Database attuale non spostato: il ripristino si riprova al prossimo avvio")
        _put_back(folder, data_dir)  # nella cartella c'è solo ciò che è stato spostato
        raise
    return folder


def _put_back(folder: Path, data_dir: Path) -> None:
    """Ritorno indietro che non blocca mai l'avvio (errore 455). Prima il -wal, poi il database: il database torna
    solo insieme al suo -wal, mai senza le ultime transazioni (errore 457). Se uno resta bloccato restano insieme
    nella cartella e l'app chiede un riavvio, che completa il ripristino ancora in attesa."""
    back: list[Path] = []
    try:
        for name in ("searchjob.db-wal", "searchjob.db"):
            if (folder / name).exists():
                (folder / name).replace(data_dir / name)
                back.append(data_dir / name)
    except OSError:
        log.exception("Database attuale non tornato al suo posto")
        for path in back:  # il -wal tornato da solo rientra accanto al suo database
            try:
                path.replace(folder / path.name)
            except OSError:
                log.exception("%s rimasto in data/ senza il suo database", path.name)
        log.error("Database fuori posto: resta in %s; al prossimo avvio il ripristino si completa", folder)
        _ask_restart(data_dir)
        return
    try:
        folder.rmdir()
    except OSError:
        log.warning("Cartella %s non rimossa", folder)


def _ask_restart(data_dir: Path) -> None:
    try:
        (data_dir / RESTORE_SIGNAL).write_text(datetime.now().isoformat(timespec="seconds"), encoding="utf-8")  # noqa: DTZ005 - ora locale, solo da leggere
    except OSError:
        log.exception("Avviso di riavvio non scritto: riavvia SearchJob per completare il ripristino")
