"""Registro del server in data/logs/server.log, a rotazione: errori con il traceback e messaggi dell'app.

Si attiva una volta all'avvio dell'app (lifespan in main.py), dopo che uvicorn ha configurato i suoi
logger; nei test è spento (SERVER_LOG=false in conftest.py).
"""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_PATH = Path(__file__).resolve().parents[3] / "data" / "logs" / "server.log"
MAX_BYTES = 2 * 1024**2
BACKUPS = 2  # server.log + 2 file vecchi
FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
# uvicorn non passa i suoi messaggi al logger principale; l'accesso (una riga per richiesta) resta fuori
TARGETS = ("", "uvicorn")
QUIET = ("httpx", "httpcore")  # una riga INFO per ogni richiesta verso l'esterno

_state: dict[str, object] = {}


def setup_server_log() -> RotatingFileHandler:
    """Collega il file a rotazione ai logger dell'app e di uvicorn (una volta sola)."""
    current = _state.get("handler")
    if isinstance(current, RotatingFileHandler):
        return current
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(LOG_PATH, maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8")
    handler.setLevel(logging.INFO)
    handler.setFormatter(logging.Formatter(FORMAT, "%Y-%m-%d %H:%M:%S"))
    root = logging.getLogger()
    _state.update(handler=handler, root_level=root.level)
    if root.level > logging.INFO or root.level == logging.NOTSET:
        root.setLevel(logging.INFO)
    for name in QUIET:
        logging.getLogger(name).setLevel(logging.WARNING)
    for name in TARGETS:
        target = logging.getLogger(name)
        if not name or not target.propagate:  # se propaga, il messaggio arriva già al logger principale
            target.addHandler(handler)
    return handler


def close_server_log() -> None:
    """Scollega e chiude il file (usato dai test)."""
    handler = _state.pop("handler", None)
    if not isinstance(handler, RotatingFileHandler):
        return
    for name in TARGETS:
        logging.getLogger(name).removeHandler(handler)
    handler.close()
    level = _state.pop("root_level", logging.WARNING)
    logging.getLogger().setLevel(level if isinstance(level, int) else logging.WARNING)
