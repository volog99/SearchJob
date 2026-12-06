"""Chiave della cassaforte senza password (spec 2026-11-12 §2): salvata protetta dall'account del sistema.
Windows: DPAPI (`CryptProtectData` di crypt32, con ctypes: nessuna libreria nuova), legata all'utente Windows.
Altri sistemi: file leggibile solo dall'utente (permessi 600). All'avvio la cassaforte si apre da sola."""

import ctypes
import logging
import os
import sys
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from searchjob.core.files import FILES_DIR

log = logging.getLogger(__name__)
_create_lock = threading.Lock()

KEY_FILE = "vault.key"
KEYS_FILE = "keys.key"  # chiave del livello delle chiavi di fonti e AI (`core.vault`): stessa protezione, il blocco non la chiude


def data_dir() -> Path:
    return FILES_DIR.parent


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, protect: bool) -> bytes:
    if sys.platform != "win32":  # mypy controlla il resto solo dove `windll` esiste
        raise OSError("DPAPI esiste solo su Windows")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(data, len(data))
    src, out = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), _Blob()
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    if not fn(ctypes.byref(src), None, None, None, None, 0x01, ctypes.byref(out)):  # 0x01: niente finestre
        raise OSError("DPAPI: chiave non leggibile da questo account")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(out.pbData)


def _protect(data: bytes) -> bytes:
    return _dpapi(data, True) if sys.platform == "win32" else data


def _unprotect(blob: bytes) -> bytes:
    return _dpapi(blob, False) if sys.platform == "win32" else blob


def save_key(key: bytes, folder: Path | None = None, name: str = KEY_FILE) -> None:
    path = (folder or data_dir()) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # permessi 600 già alla creazione (fuori da Windows)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(_protect(key))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)  # atomico: un'interruzione non lascia un file a metà
    finally:
        tmp.unlink(missing_ok=True)


def load_key(folder: Path | None = None, name: str = KEY_FILE) -> bytes | None:
    path = (folder or data_dir()) / name
    try:
        return _unprotect(path.read_bytes()) if path.exists() else None
    except OSError:
        return None  # altro PC o altro account: si torna alla master password o al ripristino


def save_keys_key(key: bytes, folder: Path | None = None) -> None:
    save_key(key, folder, KEYS_FILE)


def load_keys_key(folder: Path | None = None) -> bytes | None:
    return load_key(folder, KEYS_FILE)


def keys_key_or_create() -> bytes:
    """Chiave del livello delle chiavi. Se il file c'è ma non si legge (altro account) NON se ne crea una nuova:
    sovrascriverebbe quella buona e le chiavi salvate andrebbero perse; si segnala e si chiede di riaggiungerle."""
    with _create_lock:  # due thread alla prima creazione non devono generare due chiavi diverse
        key = load_keys_key()
        if key is not None:
            return key
        if (data_dir() / KEYS_FILE).exists():
            raise OSError("Le chiavi salvate non si leggono da questo account di Windows: "
                          "usa «Reimposta le chiavi» in Impostazioni e riaggiungile")
        key = os.urandom(32)
        save_keys_key(key)
        return key


def set_aside_keys_key() -> None:
    """Mette da parte (non cancella) un `keys.key` illeggibile, così se ne può creare uno nuovo."""
    path = data_dir() / KEYS_FILE
    if path.exists():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")  # noqa: DTZ005 - ora locale nel nome
        path.replace(path.with_name(f"{KEYS_FILE}.illeggibile-{stamp}"))


def auto_unlock(vault: Any) -> bool:
    """All'avvio: apre la cassaforte con la chiave protetta; installazione nuova → chiave casuale, salvata.
    Il livello delle chiavi si apre comunque (anche con la master password ancora da chiedere)."""
    vault.keys_readable()  # chiavi di un altro account: il resto continua a funzionare (si segnala in Impostazioni)
    opened = _open_vault(vault)
    if opened and vault.keys_readable():
        vault.migrate_keys_tier()
    return opened


def _open_vault(vault: Any) -> bool:
    if vault.is_unlocked:
        return True
    key = load_key()
    if key is not None:
        return bool(vault.unlock_with_key(key))
    if not vault.is_initialized():
        save_key(vault.setup_with_key(os.urandom(32)))
        return True
    return False  # cassaforte con master password: la si chiede una volta sola, poi `remember`


def remember(vault: Any) -> None:
    """Dopo l'ultima apertura con la master password: la chiave resta protetta e non serve più."""
    save_key(vault.key())
    if vault.keys_readable():  # altrimenti serve «Reimposta le chiavi»: la cassaforte si apre lo stesso
        vault.migrate_keys_tier()
