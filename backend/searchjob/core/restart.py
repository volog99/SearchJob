"""Uscita con un codice per lo script di avvio, che decide cosa fare: 3 = riavvio dopo «Applica» della modalità
sviluppatore, 4 = aggiornamento con un clic (`scripts/windows/avvia.ps1`, `scripts/avvio.sh`)."""

import os
import threading
import time
from collections.abc import Callable
from typing import Any

from searchjob.core import tasks

RESTART_WAIT = 120  # secondi massimi di attesa dei task in corso prima dell'uscita


def wait_and_exit(code: int, sleep: Callable[[float], None] = time.sleep,
                  exit_fn: Callable[[int], Any] = os._exit, wait: int = RESTART_WAIT) -> None:
    """Esce con `code` solo quando i task in corso sono finiti, o dopo `wait` secondi."""
    sleep(1.0)  # la risposta HTTP parte prima
    for _ in range(wait):
        if tasks.running_count() == 0:
            break
        sleep(1.0)
    exit_fn(code)


def exit_later(code: int) -> None:
    threading.Thread(target=wait_and_exit, args=(code,), daemon=True).start()
