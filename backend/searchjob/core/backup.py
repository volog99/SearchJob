"""Backup cifrato di database e file, ripristinabile su un altro PC con la master password."""

import io
import os
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from searchjob.core.vault import decrypt, derive_key, encrypt

MAGIC = b"SJBAK1"
RESTORE_DB = "searchjob.restore.db"
VAULT_KEY_ENTRY = "vault.key.raw"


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
        for name in z.namelist():
            if name == VAULT_KEY_ENTRY:
                from searchjob.core.keyguard import save_key

                save_key(z.read(name), data_dir)  # protetta per l'account di questo PC
                continue
            target = (data_dir / (RESTORE_DB if name == "searchjob.db" else name)).resolve()
            if data_dir.resolve() not in target.parents:
                raise BackupError("Percorso non valido nel backup")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(name))


def apply_pending_restore(data_dir: Path) -> bool:
    pending = data_dir / RESTORE_DB
    if pending.exists():
        for suffix in ("-wal", "-shm"):  # file del database vecchio: SQLite li riapplicherebbe al nuovo
            (data_dir / f"searchjob.db{suffix}").unlink(missing_ok=True)
        pending.replace(data_dir / "searchjob.db")
        return True
    return False
