"""Controllo per i test: nessuna scrittura SQLite aperta (regole 148–149) durante una chiamata esterna."""

import sqlite3

from searchjob.core.db import engine


def write_lock_free() -> bool:
    """True se un'altra connessione può scrivere subito (nessuna transazione di scrittura aperta)."""
    con = sqlite3.connect(engine.url.database or "", timeout=0)
    try:
        con.execute("BEGIN IMMEDIATE")
        con.rollback()
        return True
    except sqlite3.OperationalError:
        return False
    finally:
        con.close()
