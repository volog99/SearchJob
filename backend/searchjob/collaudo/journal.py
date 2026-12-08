"""File del giro solo in aggiunta (`esiti`, `passi`, `verdetti`, `pr`, `aggiunte`): scrittura con `fsync`, lettura
che salta le righe rotte. Chi scrive tiene già il blocco del registro (lock.py); chi legge non lo prende e vede solo
righe che finiscono con un a capo. Mai riscritture (`os.replace` su Windows fallisce con il file aperto).

Una riga rotta si salta e il log dice solo giro, file, numero di riga e lunghezza, mai il contenuto (note e titoli
possono avere dati personali).
"""

import logging
import os
import threading
from collections.abc import Callable, Sequence
from pathlib import Path

from pydantic import BaseModel, ValidationError

from searchjob.collaudo.schemas import CollaudoRound

logger = logging.getLogger("searchjob.collaudo.store")  # stesso logger di sempre: i filtri del log non cambiano

_warned: set[tuple[str, str, int, int]] = set()  # righe rotte già segnalate (i file si rileggono spesso)
_warned_lock = threading.Lock()


def warn(r: CollaudoRound, name: str, line_no: int, length: int) -> None:
    key = (r.cartella, name, line_no, length)
    with _warned_lock:
        if key in _warned:
            return
        _warned.add(key)
    logger.warning("Collaudo: giro %s, %s riga %d illeggibile (%d byte), saltata", r.numero, name, line_no, length)


def parse[T](validate: Callable[[bytes], T], data: bytes, offset: int,
             bad: Callable[[int, int], None] | None) -> tuple[int, list[tuple[int, T]]]:
    """Righe complete di `data` (letto da `offset`): (posizione dopo l'ultima riga intera, [(fine riga, valore)]).
    `bad(numero di riga, byte)` per ogni riga non valida; il numero vale solo leggendo da capo."""
    out: list[tuple[int, T]] = []
    pos, line_no = 0, 0
    while (nl := data.find(b"\n", pos)) != -1:
        line = data[pos:nl]
        line_no += 1
        if line.strip():
            try:
                out.append((offset + nl + 1, validate(line)))
            except ValidationError:
                if bad is not None:
                    bad(line_no, len(line))
        pos = nl + 1
    return offset + pos, out


def read[T](r: CollaudoRound, folder: Path, name: str, validate: Callable[[bytes], T]) -> list[T]:
    """Tutte le righe valide di `<giro>/<name>`; nessun file, nessuna riga."""
    try:
        data = (folder / name).read_bytes()
    except FileNotFoundError:
        return []
    return [v for _, v in parse(validate, data, 0, lambda n, size: warn(r, name, n, size))[1]]


def append(path: Path, rows: Sequence[BaseModel]) -> None:
    """Aggiunge le righe in una scrittura sola, con `fsync`. Solo con il blocco del registro già preso."""
    if not rows:
        return
    data = b"".join(row.model_dump_json().encode() + b"\n" for row in rows)
    with path.open("ab") as f:
        if os.fstat(f.fileno()).st_size > 0 and not ends_with_newline(path):
            data = b"\n" + data  # una scrittura interrotta resta una riga rotta a sé, non rovina queste
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def ends_with_newline(path: Path) -> bool:
    with path.open("rb") as f:
        f.seek(-1, os.SEEK_END)
        return f.read(1) == b"\n"


def size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0
