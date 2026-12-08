"""Prove di una prova: l'ora d'inizio («Inizia prova», solo in memoria) e le righe del Monitor del server.

All'inizio si ricorda anche l'ultima voce del buffer del Monitor; alla fine, se `since` da quella voce chiede di
azzerare (voce uscita dal buffer o Monitor ripartito), le righe sono «parziali». Senza inizio (mai segnato o server
riavviato) l'inizio è stimato e le righe sono parziali per definizione.
"""

import re
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from searchjob.monitor import MonitorEntry, since

BEFORE = timedelta(seconds=30)
MAX_ROWS = 300
ESTIMATE = timedelta(minutes=2)
KEEP_START = timedelta(minutes=30)  # `se_manca`: oltre questo l'inizio già segnato si considera abbandonato
_ITEM = re.compile(r"^[A-Z]+-\d{2,3}$")

_lock = threading.Lock()
_starts: dict[tuple[str, str], tuple[datetime, str | None]] = {}  # (colonna, voce) -> (inizio, ultima voce Monitor)


class MonitorRows(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parziale: bool
    righe: list[MonitorEntry]


def mark_start(column: str, item_id: str, if_missing: bool = False) -> datetime:
    """Segna l'inizio della prova. Con `if_missing` (riaperture e ricariche della missione) un inizio già segnato
    resta, così il Monitor non si accorcia; uno più vecchio di `KEEP_START` si considera abbandonato e si sposta."""
    now = datetime.now(UTC)
    _, entries = since(None)
    with _lock:
        old = _starts.get((column, item_id))
        if if_missing and old is not None and now - old[0] <= KEEP_START:
            return old[0]
        _starts[(column, item_id)] = (now, entries[-1].id if entries else None)
    return now


def take_start(column: str, item_id: str, end: datetime) -> tuple[datetime, bool, str | None]:
    """(inizio, stimato, ultima voce del Monitor all'inizio); l'inizio vale per una prova sola."""
    with _lock:
        found = _starts.pop((column, item_id), None)
    if found is None or found[0] > end:
        return end - ESTIMATE, True, None
    return found[0], False, found[1]


def capture(start: datetime, end: datetime, estimated: bool, mark: str | None) -> MonitorRows:
    _, entries = since(None)
    rows = [e for e in entries if start - BEFORE <= e.at <= end]
    partial = estimated or (mark is not None and since(mark)[0])
    if len(rows) > MAX_ROWS:
        rows, partial = rows[-MAX_ROWS:], True
    return MonitorRows(parziale=partial, righe=rows)


def rows_file(folder: Path, item_id: str, attempt: int) -> Path:
    if not _ITEM.fullmatch(item_id) or attempt < 1:
        raise ValueError("Voce o prova non valida")
    return folder / "monitor" / item_id / f"{attempt}.json"


def save_rows(folder: Path, item_id: str, attempt: int, rows: MonitorRows) -> None:
    path = rows_file(folder, item_id, attempt)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(rows.model_dump_json(), encoding="utf-8")
    tmp.replace(path)


def read_rows(folder: Path, item_id: str, attempt: int) -> tuple[bool, list[MonitorEntry]]:
    path = rows_file(folder, item_id, attempt)
    try:
        rows = MonitorRows.model_validate_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True, []
    return rows.parziale, rows.righe


def forget() -> None:
    """Come un riavvio del server (e per i test): gli inizi in memoria si perdono."""
    with _lock:
        _starts.clear()
