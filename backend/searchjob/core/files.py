"""Archivio file su disco (data/files), cifrati con la chiave della cassaforte quando richiesto."""

import shutil
from pathlib import Path

from searchjob.core.paths import DATA_DIR
from searchjob.core.vault import decrypt, encrypt, vault

FILES_DIR = DATA_DIR / "files"
_MAGIC = b"SJENC1"


def _safe_path(rel_path: str) -> Path:
    path = (FILES_DIR / rel_path).resolve()
    if FILES_DIR.resolve() not in path.parents:
        raise ValueError("percorso non valido")
    return path


def save_file(rel_path: str, data: bytes, *, encrypted: bool) -> str:
    path = _safe_path(rel_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_MAGIC + encrypt(vault.key(), data) if encrypted else data)
    return rel_path


def read_file(rel_path: str) -> bytes:
    raw = _safe_path(rel_path).read_bytes()
    if raw.startswith(_MAGIC):
        return decrypt(vault.key(), raw[len(_MAGIC):])
    return raw


def delete_file(rel_path: str) -> None:
    """Cancella un file dell'archivio; un file già mancante non è un errore."""
    _safe_path(rel_path).unlink(missing_ok=True)


def delete_dir(rel_path: str) -> None:
    """Cancella una cartella dell'archivio con il contenuto: mai fuori da `FILES_DIR`, mai `FILES_DIR` stessa.

    Una cartella già mancante non è un errore.
    """
    path = _safe_path(rel_path)
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
