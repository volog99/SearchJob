"""Avviso di versione nuova e richiesta di aggiornamento (spec otto funzioni §2.7).

Il controllo gira all'avvio e ogni 6 ore, solo se SearchJob è stato avviato da `avvia.ps1` (`UPDATE_ON_EXIT`).
«Aggiorna» fa uscire il server con il codice 4: `scripts/windows/aggiorna.ps1` aggiorna, riavvia e, se un passo
non riesce, torna alla versione di prima lasciando in data/ il segnale `FAILED_SIGNAL` che l'app mostra."""

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from searchjob.core import restart, startup, tasks
from searchjob.core.config import settings
from searchjob.updates.check import UpdateCheck, check

REPO = Path(__file__).resolve().parents[3]
CHECK_EVERY = 6 * 3600
UPDATE_EXIT_CODE = 4
FAILED_SIGNAL = ".aggiornamento-non-riuscito"  # stesso nome in scripts/windows/aggiorna.ps1 (test di contratto)
NOT_LAUNCHED = "L'aggiornamento con un clic funziona quando SearchJob parte da «Avvia SearchJob.bat»."

checker: Callable[[Path], UpdateCheck] = check


class UpdateStatus(BaseModel):
    enabled: bool  # avviato da avvia.ps1: si controlla e si può aggiornare
    available: bool = False  # c'è una versione nuova
    can_update: bool = False  # e si può installare adesso
    behind: int = 0
    commits: list[str] = []
    problem: str | None = None
    checked_at: datetime | None = None
    failed_at: str | None = None  # ultimo aggiornamento non riuscito (tornati alla versione di prima)
    updating: bool = False


@dataclass
class _State:
    result: UpdateCheck | None = None
    checked_at: datetime | None = None
    last: float | None = None  # orologio monotono dell'ultimo controllo periodico
    running: bool = False
    updating: bool = False


_lock = threading.Lock()
_state = _State()


def reset() -> None:
    """Stato in memoria azzerato (test)."""
    global _state
    with _lock:
        _state = _State()


def _failed_at() -> str | None:
    signal = startup.data_dir() / FAILED_SIGNAL
    if not signal.exists():
        return None
    try:
        return signal.read_text(encoding="utf-8").strip() or "?"
    except OSError:
        return "?"


def status() -> UpdateStatus:
    failed = _failed_at()
    if not settings.UPDATE_ON_EXIT:
        return UpdateStatus(enabled=False, problem=NOT_LAUNCHED, failed_at=failed)
    with _lock:
        result = _state.result
        out = UpdateStatus(enabled=True, checked_at=_state.checked_at, failed_at=failed, updating=_state.updating)
    if result is not None:
        out.available = result.ok and result.behind > 0
        out.can_update = out.available and result.problem is None
        out.behind, out.commits, out.problem = result.behind, result.commits, result.problem
    return out


def refresh() -> UpdateStatus:
    if settings.UPDATE_ON_EXIT:
        result = checker(REPO)
        with _lock:
            _state.result, _state.checked_at = result, datetime.now(UTC)
    return status()


def _refresh_once() -> None:
    try:
        refresh()
    finally:
        with _lock:
            _state.running = False


def poll_updates(now: Callable[[], float] = time.monotonic, background: bool = True) -> None:
    """Attività periodica: un controllo all'avvio e poi ogni 6 ore, in un thread suo (il fetch può durare)."""
    if not settings.UPDATE_ON_EXIT:
        return
    with _lock:
        if _state.running or (_state.last is not None and now() - _state.last < CHECK_EVERY):
            return
        _state.last, _state.running = now(), True
    if background:
        threading.Thread(target=_refresh_once, name="searchjob-updates", daemon=True).start()
    else:
        _refresh_once()


def request_update() -> UpdateStatus:
    """Il server esce con il codice 4 (finiti i task in corso); ValueError se non si può aggiornare."""
    current = status()
    if current.updating:  # secondo clic: l'uscita è già in programma
        return current
    if not current.can_update:
        raise ValueError(current.problem or "Non c'è una versione nuova da installare.")
    with _lock:
        already, _state.updating = _state.updating, True
    if not already:
        restart.exit_later(UPDATE_EXIT_CODE)
    return status()


def dismiss_failure() -> None:
    (startup.data_dir() / FAILED_SIGNAL).unlink(missing_ok=True)


tasks.register_periodic(poll_updates)
