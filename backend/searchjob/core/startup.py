"""Esito dell'ultimo avvio da `avvia.ps1` (stabilizzazione S2, errore 290).

Se la build dell'interfaccia fallisce, `scripts/setup_env.py frontend-failed` lascia un segnale in data/ e resta la
versione precedente: l'app lo dice invece di tacere. Il segnale sparisce alla prima build riuscita."""

from pathlib import Path

from pydantic import BaseModel

STALE_SIGNAL = ".interfaccia-non-aggiornata"  # stesso nome in scripts/setup_env.py (test di contratto)
RESTORE_SIGNAL = ".ripristino-da-completare"  # ripristino con lo schema vecchio: lo migra il prossimo avvio


class StartupStatus(BaseModel):
    interface_stale: bool
    since: str | None = None  # data e ora della build fallita (ISO), se leggibile
    restore_incomplete: bool = False  # serve un riavvio per completare il ripristino (errore 451)


def data_dir() -> Path:
    from searchjob.core.files import FILES_DIR

    return FILES_DIR.parent


def startup_status() -> StartupStatus:
    restore_incomplete = (data_dir() / RESTORE_SIGNAL).exists()
    signal = data_dir() / STALE_SIGNAL
    if not signal.exists():
        return StartupStatus(interface_stale=False, restore_incomplete=restore_incomplete)
    try:
        since = signal.read_text(encoding="utf-8").strip() or None
    except OSError:
        since = None
    return StartupStatus(interface_stale=True, since=since, restore_incomplete=restore_incomplete)
