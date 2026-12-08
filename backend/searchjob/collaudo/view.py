"""Vista di voci e missioni del giro (spec missioni-collaudo, «Voci e missioni nel giro aperto»).

Vista del giro corrente = copia fatta all'apertura + `aggiunte.jsonl` + file del repo, riletto quando cambiano
`mtime_ns` o dimensione. Per un id che il repo ha vince il repo (la missione intera, passi compresi); copia e aggiunte
valgono per gli id che il repo non ha. I giri passati sono copia + aggiunte. Un file non valido (anche per un id
doppio) lascia l'ultima versione buona; mai avuta, nessun elemento.

`pending` e `sync_locked` decidono le righe di `aggiunte.jsonl`: ogni id del repo nuovo **o diverso** dall'ultima
versione registrata (copia o ultima riga per id). Il confronto è sul contenuto: riaccendere il server non aggiunge
righe. Le letture non prendono mai il blocco; `sync_locked` si chiama solo con il blocco già preso.
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, TypeAdapter, ValidationError

from searchjob.collaudo import journal
from searchjob.collaudo.schemas import (
    CollaudoAddedItem,
    CollaudoAddedMission,
    CollaudoAddition,
    CollaudoItem,
    CollaudoMission,
    CollaudoRound,
)

ADDITIONS = "aggiunte.jsonl"
Kind = Literal["voce", "missione"]
Entry = CollaudoItem | CollaudoMission

_ADDITION: TypeAdapter[CollaudoAddedItem | CollaudoAddedMission] = TypeAdapter(CollaudoAddition)
_ADAPTERS: dict[Kind, TypeAdapter[list[CollaudoItem]] | TypeAdapter[list[CollaudoMission]]] = {
    "voce": TypeAdapter(list[CollaudoItem]), "missione": TypeAdapter(list[CollaudoMission])}
FILES: dict[Kind, str] = {"voce": "voci.json", "missione": "missioni.json"}


@dataclass
class _Cached:
    key: tuple[int, int]
    entries: list[Entry]


_cache: dict[str, _Cached] = {}  # percorso -> ultima versione buona (repo e copie dei giri a turno)
_cache_lock = threading.Lock()


def load(path: Path, kind: Kind) -> list[Entry]:
    """Elenco del file, con la cache per percorso; non valido o mancante: l'ultima versione buona o niente."""
    name = str(path)
    try:
        stat = path.stat()
        key = (stat.st_mtime_ns, stat.st_size)
    except OSError:
        key = None
    with _cache_lock:
        cached = _cache.get(name)
    if cached is not None and cached.key == key:
        return cached.entries
    if key is not None:
        try:
            entries: list[Entry] = list(_ADAPTERS[kind].validate_json(path.read_bytes()))
        except (OSError, ValidationError):
            pass
        else:
            if len({e.id for e in entries}) != len(entries):  # id doppio: non valido, sennò aggiunte senza fine
                return cached.entries if cached is not None else []
            with _cache_lock:
                _cache[name] = _Cached(key, entries)
            return entries
    return cached.entries if cached is not None else []


def forget() -> None:
    with _cache_lock:
        _cache.clear()


def _additions(r: CollaudoRound, folder: Path, kind: Kind) -> list[Entry]:
    rows = journal.read(r, folder, ADDITIONS, _ADDITION.validate_json)
    return [row.dati for row in rows if row.tipo == kind]


def _registered(r: CollaudoRound, folder: Path, kind: Kind) -> dict[str, Entry]:
    """Ultima versione registrata nel giro per id: copia, poi le aggiunte in ordine (vince l'ultima)."""
    out: dict[str, Entry] = {e.id: e for e in load(folder / FILES[kind], kind)}
    for entry in _additions(r, folder, kind):
        out[entry.id] = entry
    return out


def merged(r: CollaudoRound, folder: Path, kind: Kind, docs: Path | None) -> list[Entry]:
    """Vista del giro: con `docs` (giro corrente) il repo vince per i suoi id, nell'ordine del repo; poi gli altri."""
    registered = _registered(r, folder, kind)
    if docs is None:
        return list(registered.values())
    repo = load(docs / FILES[kind], kind)
    ids = {e.id for e in repo}
    return repo + [e for e in registered.values() if e.id not in ids]


def _new_rows(r: CollaudoRound, folder: Path, docs: Path) -> list[CollaudoAddedItem | CollaudoAddedMission]:
    rows: list[CollaudoAddedItem | CollaudoAddedMission] = []
    make: dict[Kind, Callable[[Entry], CollaudoAddedItem | CollaudoAddedMission]] = {
        "voce": lambda e: CollaudoAddedItem(tipo="voce", dati=_as(CollaudoItem, e)),
        "missione": lambda e: CollaudoAddedMission(tipo="missione", dati=_as(CollaudoMission, e))}
    for kind in ("voce", "missione"):
        registered = _registered(r, folder, kind)
        for entry in load(docs / FILES[kind], kind):
            if registered.get(entry.id) != entry:
                rows.append(make[kind](entry))
    return rows


def _as[M: BaseModel](model: type[M], entry: BaseModel) -> M:
    if not isinstance(entry, model):
        raise TypeError("Tipo di voce o missione inatteso")
    return entry


def pending(r: CollaudoRound, folder: Path, docs: Path) -> bool:
    """Vero se il repo ha voci o missioni non ancora registrate nel giro (lettura pura, senza blocco)."""
    return bool(_new_rows(r, folder, docs))


def sync_locked(r: CollaudoRound, folder: Path, docs: Path) -> None:
    """Registra in `aggiunte.jsonl` le voci e le missioni del repo nuove o cambiate. Solo con il blocco già preso."""
    journal.append(folder / ADDITIONS, _new_rows(r, folder, docs))
