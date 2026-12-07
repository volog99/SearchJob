"""Chi tiene il blocco di scrittura di SQLite: finché non chiude, ogni altra scrittura aspetta (anche 30 s)."""

import logging
import threading
import time

from sqlalchemy import Engine, event

log = logging.getLogger("searchjob")
_WRITES = ("INSERT", "UPDATE", "DELETE")
_KEY = "scrittura_aperta"


def watch_writes(engine: Engine, seconds: float) -> None:
    """Registra le transazioni che tengono il blocco da almeno `seconds`: prima istruzione, mai i valori."""

    @event.listens_for(engine, "after_cursor_execute")
    def _started(conn, _cursor, statement, _parameters, _context, _executemany) -> None:  # type: ignore[no-untyped-def]
        words = statement.split(None, 3)
        head = [w.upper().rstrip(";") for w in words[:2]]
        if head and (head[0] in _WRITES or head in (["BEGIN", "IMMEDIATE"], ["BEGIN", "EXCLUSIVE"])):
            # dopo l'esecuzione: il blocco è preso, l'attesa per ottenerlo non si conta
            conn.info.setdefault(_KEY, (time.monotonic(), " ".join(words[:3])))

    def _ended(conn) -> None:  # type: ignore[no-untyped-def]
        opened = conn.info.pop(_KEY, None)
        if opened and (held := time.monotonic() - opened[0]) >= seconds:
            log.warning(
                "Scrittura sul database tenuta aperta %.1f s (%s, thread %s)",
                held, opened[1], threading.current_thread().name,
            )

    event.listen(engine, "commit", _ended)
    event.listen(engine, "rollback", _ended)
