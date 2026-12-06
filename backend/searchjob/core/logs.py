"""Registro del server in data/logs/server.log, a rotazione: errori con il traceback e messaggi dell'app.

Si attiva una volta all'avvio dell'app (lifespan in main.py), dopo che uvicorn ha configurato i suoi
logger; nei test è spento (SERVER_LOG=false in conftest.py).
"""

import logging
import re
from logging.handlers import RotatingFileHandler

from searchjob.core.actor import actor, current_request
from searchjob.core.paths import DATA_DIR
from searchjob.core.redact import scrub

LOG_PATH = DATA_DIR / "logs" / "server.log"
MAX_BYTES = 2 * 1024**2
BACKUPS = 2  # server.log + 2 file vecchi
# «[u=<utente> <metodo /percorso>]» subito dopo il nome, sempre (anche «[u=- -]» fuori da una richiesta): un testo
# simile dentro il messaggio non si scambia per l'etichetta vera. «Indaga» (`actions`) legge solo le righe di chi indaga
FORMAT = "%(asctime)s %(levelname)s %(name)s: [u=%(sj_user)s %(sj_request)s] %(message)s"
NO_ONE = "-"
_UNSAFE = re.compile(r"[\s\[\]]")
# uvicorn non passa i suoi messaggi al logger principale; l'accesso (una riga per richiesta) resta fuori
TARGETS = ("", "uvicorn")
QUIET = ("httpx", "httpcore")  # una riga INFO per ogni richiesta verso l'esterno

_state: dict[str, object] = {}


class ScrubFormatter(logging.Formatter):
    """Mai una chiave nel file di registro, nemmeno nel traceback (decisione D, spec R0 §5.0)."""

    def format(self, record: logging.LogRecord) -> str:
        return scrub(super().format(record))


class ScrubbedConsole(logging.Formatter):
    """Il formato di uvicorn su stderr, con lo stesso filtro del file."""

    def __init__(self, inner: logging.Formatter) -> None:
        super().__init__()
        self.inner = inner

    def format(self, record: logging.LogRecord) -> str:
        return scrub(self.inner.format(record))


def scrub_console_handlers() -> None:
    """I gestori di uvicorn e del logger principale (stderr) non scrivono mai una chiave nel traceback."""
    for name in (*TARGETS, "uvicorn.error", "uvicorn.access"):
        for h in logging.getLogger(name).handlers:
            if isinstance(h, RotatingFileHandler) or isinstance(h.formatter, (ScrubFormatter, ScrubbedConsole)):
                continue
            h.setFormatter(ScrubbedConsole(h.formatter or logging.Formatter()))


class RequestTag(logging.Filter):
    """Aggiunge a ogni riga l'utente e la richiesta in corso (`core.actor`); vuoti nei lavori in background."""

    def filter(self, record: logging.LogRecord) -> bool:
        user = actor()
        method, _, path = (current_request() or "").partition(" ")
        # il percorso arriva già decodificato: spazi e parentesi quadre non devono chiudere l'etichetta
        record.__dict__.update(sj_user=str(user) if user else NO_ONE,
                               sj_request=f"{method} {_UNSAFE.sub('_', path)[:200]}" if user and path else NO_ONE)
        return True


def setup_server_log() -> RotatingFileHandler:
    """Collega il file a rotazione ai logger dell'app e di uvicorn (una volta sola)."""
    current = _state.get("handler")
    if isinstance(current, RotatingFileHandler):
        return current
    scrub_console_handlers()
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(LOG_PATH, maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8")
    handler.setLevel(logging.INFO)
    handler.setFormatter(ScrubFormatter(FORMAT, "%Y-%m-%d %H:%M:%S"))
    handler.addFilter(RequestTag())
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
