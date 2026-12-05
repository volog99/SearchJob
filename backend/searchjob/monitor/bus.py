"""Buffer in memoria del monitor: ultime 500 voci, id «avvio:numero», contesto dell'attività per thread.

Niente qui solleva verso chi pubblica: un guasto del monitor non ferma né cambia un lavoro, e le eccezioni del
codice osservato escono invariate da `step` e `activity`.
"""

import contextlib
import contextvars
import logging
import threading
import time
import uuid
from collections import deque
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel

from searchjob.monitor.failures import failure_of
from searchjob.monitor.schemas import ActivityEvent, Event, MonitorEntry, Phase

logger = logging.getLogger(__name__)

BOOT = uuid.uuid4().hex[:8]  # cambia a ogni avvio: un id di un altro avvio fa ripartire il client da capo
MAX_ENTRIES = 500

_lock = threading.Lock()
_entries: deque[tuple[int, MonitorEntry]] = deque(maxlen=MAX_ENTRIES)
_counter = 0


def _new_row() -> str:
    return uuid.uuid4().hex[:16]


def _append(activity_id: str | None, row_id: str, phase: Phase, event: Event) -> None:
    global _counter
    with _lock:
        _counter += 1
        entry = MonitorEntry(id=f"{BOOT}:{_counter}", at=datetime.now(UTC), activity_id=activity_id, row_id=row_id,
                      phase=phase, event=event)
        _entries.append((_counter, entry))


def _safe(fn: Callable[..., None], *args: Any) -> None:
    try:
        fn(*args)
    except Exception:  # noqa: BLE001 - il monitor non fa mai fallire chi lo usa
        logger.debug("Monitor: voce non registrata", exc_info=True)


def _with(event: Any, auto: dict[str, Any], updates: dict[str, Any]) -> Any:
    """L'evento con i campi nuovi, validati dallo schema (anche la pulizia dei nomi). Se gli aggiornamenti non
    reggono lo schema restano solo i campi automatici; se nemmeno quelli, l'evento com'era."""
    model: type[BaseModel] = type(event)
    auto = {k: v for k, v in auto.items() if k in model.model_fields}
    base = event.model_dump()
    for data in ({**base, **updates, **auto}, {**base, **auto}):
        try:
            return model.model_validate(data)
        except Exception:  # noqa: BLE001 - campo sbagliato: si prova senza
            continue
    return event


class Activity:
    """Gruppo di eventi (un lavoro, una pianificazione). Pigra: compare solo al primo evento o se fallisce."""

    def __init__(self, event: ActivityEvent, lazy: bool) -> None:
        self.id = _new_row()
        self._event: ActivityEvent = event
        self._lazy = lazy
        self._started = False
        self._final: dict[str, Any] = {}
        self._t0 = time.monotonic()
        self._open_lock = threading.Lock()
        self._once: set[str] = set()  # eventi già pubblicati con `publish_once`

    def _first_time(self, event: Event) -> bool:
        key = event.model_dump_json()
        with self._open_lock:
            if key in self._once:
                return False
            self._once.add(key)
            return True

    def _open(self) -> None:
        with self._open_lock:
            if self._started:
                return
            self._started = True
            _append(self.id, self.id, "inizio", self._event)  # dentro il lucchetto: nessun figlio esce prima

    def update(self, **fields: Any) -> None:
        """Aggiorna la riga dell'attività (es. `progress`); in un'attività pigra non ancora comparsa solo in memoria."""
        try:
            self._event = _with(self._event, {}, fields)
            if self._started:
                _append(self.id, self.id, "info", self._event)
        except Exception:  # noqa: BLE001
            logger.debug("Monitor: aggiornamento non registrato", exc_info=True)

    def end(self, **fields: Any) -> None:
        """Campi della fine (es. `status="riprova"`), applicati all'uscita dal contesto."""
        self._final.update(fields)

    def _close(self, exc: BaseException | None) -> None:
        if exc is None and self._lazy and not self._started:
            return  # pianificazione muta: non compare
        auto: dict[str, Any] = {"seconds": round(time.monotonic() - self._t0, 3)}
        if exc is not None and "status" not in self._final:
            auto |= {"status": "errore", "failure": failure_of(exc)}
        elif "status" not in self._final:
            auto["status"] = "fatto"
        self._open()
        _append(self.id, self.id, "fine", _with(self._event, auto, self._final))


_current: contextvars.ContextVar[Activity | None] = contextvars.ContextVar("monitor_activity", default=None)


def _emit(row_id: str, phase: Phase, event: Event) -> None:
    act = _current.get()
    if act is not None:
        act._open()
    _append(act.id if act is not None else None, row_id, phase, event)


def publish(event: Event) -> None:
    """Un evento singolo (`phase="info"`), legato all'attività in corso nel contesto, se c'è."""
    _safe(_emit, _new_row(), "info", event)


def _emit_once(event: Event) -> None:
    act = _current.get()
    if act is None or act._first_time(event):
        _emit(_new_row(), "info", event)


def publish_once(event: Event) -> None:
    """Come `publish`, ma lo stesso evento compare una volta sola nell'attività in corso (es. un ruolo chiesto per
    ogni annuncio senza AI collegata: una riga, non una per annuncio). Fuori da un'attività compare sempre."""
    _safe(_emit_once, event)


class Step:
    """Un'operazione con inizio e fine sulla stessa riga; `update` aggiunge i campi della fine (annunci, token…)."""

    def __init__(self, event: Event) -> None:
        self.row_id = _new_row()
        self._event = event
        self._updates: dict[str, Any] = {}
        self._t0 = time.monotonic()

    def update(self, **fields: Any) -> None:
        self._updates.update(fields)

    def _finish(self, exc: BaseException | None) -> None:
        auto: dict[str, Any] = {"seconds": round(time.monotonic() - self._t0, 3)}
        chosen = self._updates.get("outcome") not in (None, "in_corso")
        if exc is not None and not chosen:
            auto |= {"outcome": "errore", "failure": failure_of(exc)}  # l'esito scelto a mano (rimandata) resta
        elif not chosen:
            auto["outcome"] = "ok"
        _emit(self.row_id, "fine", _with(self._event, auto, self._updates))


@contextlib.contextmanager
def step(event: Event) -> Iterator[Step]:
    """Pubblica l'inizio («in corso»); all'uscita la fine con i secondi. Con un'eccezione: esito «errore» e categoria
    (salvo un esito scelto con `update`), poi l'eccezione esce invariata."""
    current = Step(event)
    _safe(_emit, current.row_id, "inizio", event)
    try:
        yield current
    except BaseException as exc:
        _safe(current._finish, exc)
        raise
    _safe(current._finish, None)


@contextlib.contextmanager
def activity(event: ActivityEvent, *, lazy: bool = False) -> Iterator[Activity]:
    """Lega al gruppo gli eventi pubblicati qui dentro (stesso thread o contesto copiato). Con `lazy` il gruppo
    compare solo al primo evento o se esce un'eccezione."""
    current = Activity(event, lazy)
    token = _current.set(current)
    if not lazy:
        _safe(current._open)
    try:
        yield current
    except BaseException as exc:
        _safe(current._close, exc)
        raise
    finally:
        with contextlib.suppress(ValueError):  # contesto diverso da quello d'ingresso: nulla da ripristinare
            _current.reset(token)
    _safe(current._close, None)


def since(last_id: str | None) -> tuple[bool, list[MonitorEntry]]:
    """Voci dopo `last_id`. Primo collegamento (nessun id): tutto, senza azzerare. Id di un altro avvio,
    malformato o più vecchio del buffer: (True, tutto il buffer), il client azzera la vista."""
    with _lock:
        items, counter = list(_entries), _counter
    everything = [entry for _, entry in items]
    if last_id is None:
        return False, everything
    boot, _, number = last_id.partition(":")
    oldest = items[0][0] if items else counter + 1
    valid = number.isascii() and number.isdigit() and len(number) <= 18  # prima di int(): niente numeri enormi
    if boot != BOOT or not valid or not oldest - 1 <= int(number) <= counter:
        return True, everything
    return False, [entry for n, entry in items if n > int(number)]


def restart() -> None:
    """Solo per le prove (rotta di sviluppo): come un riavvio del server, buffer vuoto e id d'avvio nuovo."""
    global BOOT
    with _lock:
        BOOT = uuid.uuid4().hex[:8]
        _entries.clear()


def clear() -> None:
    """Solo per i test."""
    with _lock:
        _entries.clear()
