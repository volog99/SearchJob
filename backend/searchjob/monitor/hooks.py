"""Agganci del monitor ai moduli che non possono importarlo (`core`): lavori e pianificazioni di `core/tasks.py`.

Si registrano all'importazione di `searchjob.monitor`. All'attività vanno solo il tipo del lavoro (o il nome della
funzione pianificata), lo stato, il tentativo e la percentuale: mai payload, fasi di `report`, risultato o errore.
"""

import contextlib
import re
from collections.abc import Callable, Iterator

from searchjob.core import tasks
from searchjob.monitor import bus
from searchjob.monitor.failures import failure_of
from searchjob.monitor.schemas import ActivityEvent

_STATUS = {"done": "fatto", "error": "errore", "queued": "riprova"}
_IDENT = re.compile(r"^[a-z0-9_.\-]{0,80}$")


def _name(value: str) -> str:
    """Il nome se è un identificatore nostro; altrimenti vuoto (la finestra dice «Operazione in corso»)."""
    return value if isinstance(value, str) and _IDENT.match(value) else ""


class Observer:
    """Implementa `core.tasks.TaskObserver` con le attività del monitor."""

    @contextlib.contextmanager
    def task(self, kind: str, attempt: int) -> Iterator[Callable[[str, BaseException | None], None]]:
        with bus.activity(ActivityEvent(kind="lavoro", name=_name(kind), attempt=max(0, attempt))) as act:
            def finish(status: str, exc: BaseException | None) -> None:
                fields: dict[str, object] = {"status": _STATUS.get(status, "errore")}
                if exc is not None and status != "done":
                    fields["failure"] = failure_of(exc)
                act.end(**fields)

            yield finish

    def progress(self, percent: int) -> None:
        current = bus._current.get()
        if current is not None:
            current.update(progress=percent)

    @contextlib.contextmanager
    def periodic(self, name: str) -> Iterator[None]:
        with bus.activity(ActivityEvent(kind="pianificazione", name=_name(name)), lazy=True):
            yield


OBSERVER = Observer()
tasks.set_observer(OBSERVER)
