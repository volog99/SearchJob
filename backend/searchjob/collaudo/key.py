"""Chiave locale dello script della sessione `collaudo` (spec, «Come scrive la sessione collaudo»).

La scrive solo il server della colonna «carlo», all'avvio, in `<registro>/.chiave-carlo` (file temporaneo e
`os.replace`): il server del capo non la tocca, così un suo riavvio non la invalida. Vale solo da 127.0.0.1 e solo
sulle rotte ammesse (le sceglie `api/routes/collaudo.py`); il confronto è con `hmac.compare_digest` sulla chiave in
memoria, non sul file. Mai nei log, nel repo o negli esiti.
"""

import hmac
import logging
import os
import secrets
import threading

from searchjob.collaudo import store
from searchjob.core.config import settings

logger = logging.getLogger(__name__)

KEY_FILE = ".chiave-carlo"
HEADER = "X-Collaudo-Chiave"
LOCAL_HOST = "127.0.0.1"

_lock = threading.Lock()
_key: str | None = None


def write_key() -> None:
    """Chiave nuova a ogni avvio del server «carlo»; con il registro non disponibile nessuna chiave (e nessun blocco
    dell'avvio: la finestra lo dice)."""
    global _key
    if settings.COLLAUDO_COLONNA != "carlo":
        return
    tmp = None
    try:
        base = store.registry()
        value = secrets.token_urlsafe(32)
        tmp = base / f"{KEY_FILE}.{secrets.token_hex(4)}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(value)
        os.replace(tmp, base / KEY_FILE)
    except (store.RegistryUnavailable, OSError):
        if tmp is not None:
            tmp.unlink(missing_ok=True)  # nessuna copia della chiave lasciata a metà
        logger.warning("Collaudo: chiave locale non scritta, registro non disponibile")
        return
    with _lock:
        _key = value


def key_ok(header: str | None, host: str | None) -> bool:
    with _lock:
        expected = _key
    if settings.COLLAUDO_COLONNA != "carlo" or expected is None or header is None or host != LOCAL_HOST:
        return False
    return hmac.compare_digest(header.encode(), expected.encode())


def forget() -> None:
    """Solo per i test: nessuna chiave in memoria."""
    global _key
    with _lock:
        _key = None
