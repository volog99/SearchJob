"""Registro del collaudo su file, fuori dal repo: giri, voci copiate all'apertura, esiti solo in aggiunta.

```
<registro>/.lock                         blocco tra processi (lock.py)
<registro>/giri/<n>-<aaaammgg>/giro.json  versione, data, hash delle voci, nota
<registro>/giri/<n>-<aaaammgg>/voci.json  copia delle voci del repo all'apertura (il giro resta leggibile)
<registro>/giri/<n>-<aaaammgg>/esiti.jsonl una riga per prova; stato = ultima riga per (voce, colonna)
```
Le scritture prendono il blocco; le letture no e leggono solo righe che finiscono con un a capo. Una riga rotta si
salta e il log dice solo giro, numero di riga e lunghezza, mai il contenuto (note e titoli possono avere dati
personali).
"""

import hashlib
import logging
import os
import re
import shutil
import subprocess
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from searchjob.collaudo import evidence, lock
from searchjob.collaudo.schemas import (
    CollaudoAttempt,
    CollaudoAttemptIn,
    CollaudoGroup,
    CollaudoItem,
    CollaudoItemState,
    CollaudoRound,
    Column,
)
from searchjob.core import clock
from searchjob.core.config import settings
from searchjob.core.paths import DATA_DIR
from searchjob.monitor import MonitorEntry

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[3]
DOCS_DIR = REPO / "docs" / "collaudo"
ROUNDS = "giri"
_ROUND_DIR = re.compile(r"^(\d{1,6})-\d{8}$")
_ITEMS = TypeAdapter(list[CollaudoItem])
_GROUPS = TypeAdapter(list[CollaudoGroup])
_warned: set[tuple[str, int, int]] = set()  # righe rotte già segnalate (lo stato si rilegge spesso)
_warned_lock = threading.Lock()


class RegistryUnavailable(Exception):
    def __init__(self, path: Path) -> None:
        self.path = path
        super().__init__(f"Registro del collaudo non disponibile: {path}")


class NoRound(Exception):
    def __init__(self) -> None:
        super().__init__("Nessun giro di collaudo aperto: apri il primo giro")


class ItemsUnavailable(Exception):
    def __init__(self) -> None:
        super().__init__("Voci del collaudo non leggibili (docs/collaudo/voci.json): giro non aperto")


class UnknownItem(Exception):
    def __init__(self, item_id: str, number: int) -> None:
        super().__init__(f"La voce {item_id} non è nel giro {number}: i due server hanno voci di versioni diverse?")


class UnknownShot(Exception):
    def __init__(self) -> None:
        super().__init__("Screenshot non trovato per questa voce: caricalo di nuovo")


class StaleOffset(Exception):
    """Posizione del flusso non valida per questo file: il client rifà la vista da capo."""


def registry_path() -> Path:
    return Path(settings.COLLAUDO_DIR) if settings.COLLAUDO_DIR else DATA_DIR / "collaudo"


def registry() -> Path:
    """Cartella del registro, creata se manca; `RegistryUnavailable` se non si crea o non si scrive."""
    path = registry_path()
    try:
        (path / ROUNDS).mkdir(parents=True, exist_ok=True)
        with (path / lock.LOCK_NAME).open("ab"):
            pass
    except OSError:
        raise RegistryUnavailable(path) from None
    return path


def round_folder(r: CollaudoRound) -> Path:
    if not _ROUND_DIR.fullmatch(r.cartella):
        raise ValueError("Cartella del giro non valida")
    return registry() / ROUNDS / r.cartella


def _numbered(base: Path) -> list[tuple[int, Path]]:
    out = []
    for child in base.iterdir():
        match = _ROUND_DIR.fullmatch(child.name)
        if match and child.is_dir():
            out.append((int(match.group(1)), child))
    return sorted(out)


def rounds() -> list[CollaudoRound]:
    """Giri in ordine di numero; una cartella senza `giro.json` leggibile non è un giro."""
    out = []
    for _, folder in _numbered(registry() / ROUNDS):
        try:
            out.append(CollaudoRound.model_validate_json((folder / "giro.json").read_text(encoding="utf-8")))
        except (OSError, ValidationError):
            continue
    return out


def current_round() -> CollaudoRound | None:
    found = rounds()
    return found[-1] if found else None


def _version() -> str:
    try:
        out = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True,
                             text=True, encoding="utf-8", errors="replace", timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return "sconosciuta"
    value = out.stdout.strip()
    return value if out.returncode == 0 and re.fullmatch(r"[0-9a-f]{4,40}", value) else "sconosciuta"


def open_round(note: str | None) -> CollaudoRound:
    """Giro nuovo con le voci del repo di questo server: numero = massimo + 1, sotto il blocco."""
    try:
        raw = (DOCS_DIR / "voci.json").read_bytes()
        _ITEMS.validate_json(raw)
    except (OSError, ValidationError):
        raise ItemsUnavailable() from None
    version = _version()  # `git` (fino a 5 s) e la lettura delle voci fuori dal blocco: l'altro server non aspetta
    base = registry()
    with lock.hold(base):
        numbers = [n for n, _ in _numbered(base / ROUNDS)]
        number = max(numbers, default=0) + 1
        now = datetime.now(UTC)
        r = CollaudoRound(numero=number, cartella=f"{number}-{now.astimezone(clock.ROME):%Y%m%d}",
                          versione=version, aperto=now, hash_voci=hashlib.sha256(raw).hexdigest()[:16], nota=note)
        tmp = base / ROUNDS / f".nuovo-{uuid.uuid4().hex[:8]}"
        try:
            tmp.mkdir()
            (tmp / "voci.json").write_bytes(raw)
            (tmp / "esiti.jsonl").write_bytes(b"")
            (tmp / "giro.json").write_text(r.model_dump_json(indent=1), encoding="utf-8")
            tmp.rename(base / ROUNDS / r.cartella)  # chi legge vede il giro intero o niente
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
    return r


def _cached_items(path: Path) -> list[CollaudoItem]:
    stat = path.stat()
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    with _items_lock:
        if key in _items_cache:
            return _items_cache[key]
    items = _ITEMS.validate_json(path.read_bytes())
    with _items_lock:
        _items_cache.clear()
        _items_cache[key] = items
    return items


_items_cache: dict[tuple[str, int, int], list[CollaudoItem]] = {}
_items_lock = threading.Lock()


def items(r: CollaudoRound) -> list[CollaudoItem]:
    """Voci del giro (la copia fatta all'apertura, non il repo di oggi)."""
    return _cached_items(round_folder(r) / "voci.json")


def groups() -> list[CollaudoGroup]:
    """Gruppi dal repo di questo server; nessun file, nessun gruppo."""
    try:
        return _GROUPS.validate_json((DOCS_DIR / "gruppi.json").read_bytes())
    except (OSError, ValidationError):
        return []


def _warn(r: CollaudoRound, line_no: int, length: int) -> None:
    key = (r.cartella, line_no, length)
    with _warned_lock:
        if key in _warned:
            return
        _warned.add(key)
    logger.warning("Collaudo: giro %s, riga %d illeggibile (%d byte), saltata", r.numero, line_no, length)


def _parse(r: CollaudoRound, data: bytes, offset: int, warn: bool) -> tuple[int, list[tuple[int, CollaudoAttempt]]]:
    """Righe complete di `data` (letto da `offset`): (posizione dopo l'ultima riga intera, [(fine riga, prova)]).
    Il numero di riga dell'avviso vale solo leggendo da capo (`warn`): il flusso salta le righe rotte in silenzio."""
    out: list[tuple[int, CollaudoAttempt]] = []
    pos, line_no = 0, 0
    while (nl := data.find(b"\n", pos)) != -1:
        line = data[pos:nl]
        line_no += 1
        if line.strip():
            try:
                out.append((offset + nl + 1, CollaudoAttempt.model_validate_json(line)))
            except ValidationError:
                if warn:
                    _warn(r, line_no, len(line))
        pos = nl + 1
    return offset + pos, out


def _all(r: CollaudoRound) -> list[CollaudoAttempt]:
    try:
        data = (round_folder(r) / "esiti.jsonl").read_bytes()
    except FileNotFoundError:
        return []
    return [a for _, a in _parse(r, data, 0, warn=True)[1]]


def tail(r: CollaudoRound, offset: int) -> tuple[int, list[tuple[int, CollaudoAttempt]]]:
    """Prove scritte da `offset` (byte) in poi, solo righe intere, ognuna con la posizione dopo il suo a capo.
    `StaleOffset` se la posizione è fuori dal file o non sta all'inizio di una riga."""
    path = round_folder(r) / "esiti.jsonl"
    with path.open("rb") as f:
        size = os.fstat(f.fileno()).st_size
        if offset < 0 or offset > size:
            raise StaleOffset()
        if offset > 0:
            f.seek(offset - 1)
            if f.read(1) != b"\n":
                raise StaleOffset()
        data = f.read()
    return _parse(r, data, offset, warn=False)


def _check_item(r: CollaudoRound, item_id: str) -> None:
    if item_id not in {i.id for i in items(r)}:
        raise UnknownItem(item_id, r.numero)


def begin(column: Column, item_id: str) -> datetime:
    """«Inizia prova»: l'ora resta in memoria fino all'esito di quella colonna."""
    r = current_round()
    if r is None:
        raise NoRound()
    _check_item(r, item_id)
    return evidence.mark_start(column, item_id)


def record(column: Column, data: CollaudoAttemptIn) -> CollaudoAttempt:
    """Aggiunge una prova al giro corrente, sotto il blocco: numero = ultima prova della voce + 1 (le due colonne
    contano insieme, così prove, screenshot e righe del Monitor non si sovrappongono)."""
    base = registry()
    with lock.hold(base):
        r = current_round()
        if r is None:
            raise NoRound()
        _check_item(r, data.voce)
        if data.bloccata_da is not None:
            _check_item(r, data.bloccata_da)
        folder = base / ROUNDS / r.cartella
        shots = folder / "screenshot" / data.voce
        if any(not (shots / name).is_file() for name in data.screenshot):
            raise UnknownShot()
        number = max((a.prova for a in _all(r) if a.voce == data.voce), default=0) + 1
        end = datetime.now(UTC)
        start, estimated, mark = evidence.take_start(column, data.voce, end)
        rows = evidence.capture(start, end, estimated, mark)
        evidence.save_rows(folder, data.voce, number, rows)
        attempt = CollaudoAttempt(**data.model_dump(), colonna=column, prova=number, inizio=start, fine=end,
                                  inizio_stimato=estimated, monitor_parziale=rows.parziale)
        line = attempt.model_dump_json().encode() + b"\n"
        with (folder / "esiti.jsonl").open("ab") as f:
            if os.fstat(f.fileno()).st_size > 0 and not _ends_with_newline(folder / "esiti.jsonl"):
                line = b"\n" + line  # una scrittura interrotta resta una riga rotta a sé, non rovina questa
            f.write(line)
            f.flush()
            os.fsync(f.fileno())
    return attempt


def _ends_with_newline(path: Path) -> bool:
    with path.open("rb") as f:
        f.seek(-1, os.SEEK_END)
        return f.read(1) == b"\n"


def state(r: CollaudoRound) -> list[CollaudoItemState]:
    """Ultima prova per (voce, colonna), solo per le voci provate almeno una volta, nell'ordine del giro."""
    last: dict[str, dict[str, CollaudoAttempt]] = {}
    for a in _all(r):
        last.setdefault(a.voce, {})[a.colonna] = a
    order = {i.id: n for n, i in enumerate(items(r))}
    return [CollaudoItemState(voce=v, carlo=cols.get("carlo"), capo=cols.get("capo"))
            for v, cols in sorted(last.items(), key=lambda kv: order.get(kv[0], len(order)))]


def history(r: CollaudoRound, item_id: str) -> list[CollaudoAttempt]:
    """Tutte le prove della voce nel giro, di tutte e due le colonne, la più recente in alto."""
    return sorted((a for a in _all(r) if a.voce == item_id), key=lambda a: a.prova, reverse=True)


def monitor_rows(r: CollaudoRound, item_id: str, attempt: int) -> tuple[bool, list[MonitorEntry]]:
    """(parziale, righe del Monitor) salvate alla fine della prova; nessun file: (True, [])."""
    return evidence.read_rows(round_folder(r), item_id, attempt)


def find_round(number: int) -> CollaudoRound | None:
    return next((r for r in rounds() if r.numero == number), None)
