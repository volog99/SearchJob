"""Registro del collaudo su file, fuori dal repo: giri, voci copiate all'apertura, esiti solo in aggiunta.

```
<registro>/.lock                         blocco tra processi (lock.py)
<registro>/giri/<n>-<aaaammgg>/giro.json  versione, data, hash delle voci, nota
<registro>/giri/<n>-<aaaammgg>/voci.json  copia delle voci del repo all'apertura (il giro resta leggibile)
<registro>/giri/<n>-<aaaammgg>/missioni.json copia delle missioni all'apertura, se il repo le ha
<registro>/giri/<n>-<aaaammgg>/esiti.jsonl una riga per prova; stato = ultima riga per (voce, colonna)
<registro>/giri/<n>-<aaaammgg>/aggiunte.jsonl voci e missioni del repo nuove o cambiate durante il giro (view.py)
<registro>/giri/<n>-<aaaammgg>/passi.jsonl prova fatta da un passo: voce, prova, missione
<registro>/giri/<n>-<aaaammgg>/verdetti.jsonl, pr.jsonl  verdetti e PR collegate (ledger.py, states.py)
```
Le scritture prendono il blocco; le letture no e leggono solo righe che finiscono con un a capo (journal.py). Un
server vecchio ignora i file nuovi senza perdite.
"""

import hashlib
import os
import re
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from searchjob.collaudo import evidence, git, journal, lock, view
from searchjob.collaudo.schemas import (
    CollaudoAttempt,
    CollaudoAttemptIn,
    CollaudoGroup,
    CollaudoItem,
    CollaudoItemState,
    CollaudoMission,
    CollaudoRound,
    CollaudoStepLink,
    Column,
)
from searchjob.core import clock
from searchjob.core.config import settings
from searchjob.core.paths import DATA_DIR
from searchjob.monitor import MonitorEntry

REPO = Path(__file__).resolve().parents[3]
DOCS_DIR = REPO / "docs" / "collaudo"
ROUNDS = "giri"
STEPS = "passi.jsonl"
_ROUND_DIR = re.compile(r"^(\d{1,6})-\d{8}$")
_ITEMS = TypeAdapter(list[CollaudoItem])
_MISSIONS = TypeAdapter(list[CollaudoMission])
_GROUPS = TypeAdapter(list[CollaudoGroup])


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


class UnknownStep(Exception):
    def __init__(self, mission_id: str, item_id: str) -> None:
        super().__init__(f"La missione {mission_id} non ha un passo {item_id} per questa colonna")


class PastRound(Exception):
    def __init__(self, number: int) -> None:
        super().__init__(f"Il giro {number} è chiuso: si scrive solo nel giro corrente")


def docs_dir() -> Path:
    """Cartella di voci, gruppi e missioni del repo (`SEARCHJOB_COLLAUDO_DOCS_DIR` solo nelle prove)."""
    return Path(settings.COLLAUDO_DOCS_DIR) if settings.COLLAUDO_DOCS_DIR else DOCS_DIR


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
    """Versione del codice che gira: lo SHA di `HEAD` letto all'avvio (git.py), senza processi."""
    sha = git.start_sha()
    return sha[:7] if sha else "sconosciuta"


def _missions_copy(docs: Path) -> bytes | None:
    """`missioni.json` del repo se è valido; altrimenti il giro si apre senza copia (schermata E)."""
    try:
        raw = (docs / "missioni.json").read_bytes()
        _MISSIONS.validate_json(raw)
    except (OSError, ValidationError):
        return None
    return raw


def open_round(note: str | None) -> CollaudoRound:
    """Giro nuovo con le voci (obbligatorie) e le missioni del repo di questo server: numero = massimo + 1, sotto il
    blocco."""
    docs = docs_dir()
    try:
        raw = (docs / "voci.json").read_bytes()
        _ITEMS.validate_json(raw)
    except (OSError, ValidationError):
        raise ItemsUnavailable() from None
    raw_missions = _missions_copy(docs)  # letture fuori dal blocco: l'altro server non aspetta
    version = _version()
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
            if raw_missions is not None:
                (tmp / "missioni.json").write_bytes(raw_missions)
            (tmp / "esiti.jsonl").write_bytes(b"")
            (tmp / "giro.json").write_text(r.model_dump_json(indent=1), encoding="utf-8")
            tmp.rename(base / ROUNDS / r.cartella)  # chi legge vede il giro intero o niente
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
    return r


def _docs_for(r: CollaudoRound) -> Path | None:
    """Il repo conta solo per il giro corrente: i giri passati sono copia + aggiunte."""
    current = current_round()
    return docs_dir() if current is not None and current.cartella == r.cartella else None


def items(r: CollaudoRound) -> list[CollaudoItem]:
    """Voci del giro: copia + aggiunte + repo (giro corrente). Lettura pura, senza blocco."""
    return [i for i in view.merged(r, round_folder(r), "voce", _docs_for(r)) if isinstance(i, CollaudoItem)]


def missions(r: CollaudoRound) -> list[CollaudoMission]:
    """Missioni del giro: copia + aggiunte + repo (giro corrente). Lettura pura, senza blocco."""
    return [m for m in view.merged(r, round_folder(r), "missione", _docs_for(r)) if isinstance(m, CollaudoMission)]


def sync_additions(r: CollaudoRound) -> None:
    """Registra voci e missioni nuove del repo nel giro corrente; prende il blocco solo se c'è qualcosa da scrivere.
    Mai dentro un altro blocco (non è rientrante)."""
    docs = _docs_for(r)
    if docs is None or not view.pending(r, round_folder(r), docs):
        return
    with lock.hold(registry()):
        _sync_locked(r)


def _sync_locked(r: CollaudoRound) -> None:
    """L'unica funzione che scrive `aggiunte.jsonl`: solo con il blocco già preso."""
    docs = _docs_for(r)
    if docs is not None:
        view.sync_locked(r, round_folder(r), docs)


def groups() -> list[CollaudoGroup]:
    """Gruppi dal repo di questo server; nessun file, nessun gruppo."""
    try:
        return _GROUPS.validate_json((docs_dir() / "gruppi.json").read_bytes())
    except (OSError, ValidationError):
        return []


def _parse(r: CollaudoRound, data: bytes, offset: int, warn: bool) -> tuple[int, list[tuple[int, CollaudoAttempt]]]:
    """Righe complete di `esiti.jsonl` (journal.parse). Il numero di riga dell'avviso vale solo leggendo da capo
    (`warn`): il flusso salta le righe rotte in silenzio."""
    bad = (lambda n, size: journal.warn(r, "esiti.jsonl", n, size)) if warn else None
    return journal.parse(CollaudoAttempt.model_validate_json, data, offset, bad)


def _all(r: CollaudoRound) -> list[CollaudoAttempt]:
    try:
        data = (round_folder(r) / "esiti.jsonl").read_bytes()
    except FileNotFoundError:
        return []
    return [a for _, a in _parse(r, data, 0, warn=True)[1]]


def attempts(r: CollaudoRound) -> list[CollaudoAttempt]:
    """Tutte le prove del giro, in ordine di scrittura."""
    return _all(r)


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


def begin(column: Column, item_id: str, if_missing: bool = False) -> datetime:
    """«Inizia prova»: l'ora resta in memoria fino all'esito di quella colonna. Con `if_missing` (`se_manca`) un
    inizio già segnato non si sposta, salvo se è più vecchio di 30 minuti."""
    r = current_round()
    if r is None:
        raise NoRound()
    _check_item(r, item_id)
    return evidence.mark_start(column, item_id, if_missing=if_missing)


def current_for_write(giro: int | None) -> CollaudoRound:
    """Giro corrente per una scrittura; `giro`, se c'è, deve essere proprio quello (un giro passato è fermo)."""
    r = current_round()
    if r is None:
        raise NoRound()
    if giro is not None and giro != r.numero:
        raise PastRound(giro)
    return r


def _check_step(r: CollaudoRound, column: Column, mission_id: str, item_id: str) -> None:
    mission = next((m for m in missions(r) if m.id == mission_id), None)
    if mission is None or not any(s.voce == item_id and s.chi == column for s in mission.passi):
        raise UnknownStep(mission_id, item_id)


def record(column: Column, data: CollaudoAttemptIn, missione: str | None = None,
           giro: int | None = None) -> CollaudoAttempt:
    """Aggiunge una prova al giro corrente, sotto il blocco: numero = ultima prova della voce + 1 (le due colonne
    contano insieme, così prove, screenshot e righe del Monitor non si sovrappongono). Con `missione`, subito dopo
    l'esito e sotto lo stesso blocco, la riga di `passi.jsonl`: la missione deve avere la voce in un passo di questa
    colonna (`UnknownStep`, 422)."""
    base = registry()
    with lock.hold(base):
        r = current_for_write(giro)
        _sync_locked(r)  # la voce nuova del repo è in `aggiunte.jsonl` prima dell'esito
        _check_item(r, data.voce)
        if data.bloccata_da is not None:
            _check_item(r, data.bloccata_da)
        if missione is not None:
            _check_step(r, column, missione, data.voce)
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
        journal.append(folder / "esiti.jsonl", [attempt])
        if missione is not None:
            journal.append(folder / STEPS, [CollaudoStepLink(voce=data.voce, prova=number, missione=missione)])
    return attempt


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
