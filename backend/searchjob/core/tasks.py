"""Operazioni lunghe in background con stato persistito (analisi, invii, ricerche)."""

import contextlib
import contextvars
import logging
import threading
import traceback
import uuid
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

import httpx
from sqlalchemy import JSON, Column
from sqlmodel import Field, Session, SQLModel, col, select, update

from searchjob.core.errors import friendly, redact

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
# Corsie: un thread ciascuna. Ciò che l'utente aspetta a schermo non attende i lavori lunghi di sfondo,
# la scoperta delle fonti (lunga, mensile) non blocca la ricerca annunci e gli scaricamenti grandi (dati ESCO,
# modello locale: decine di minuti) non fermano ricerca, CV e controlli.
LANES = ("interactive", "background", "discovery", "downloads")
DEFAULT_LANE = "background"
QUEUED_TOO_LONG = timedelta(hours=6)
ORPHAN_AFTER = timedelta(minutes=10)
_registry: dict[str, Callable[[dict], dict]] = {}
_lanes: dict[str, str] = {}
_attempts: dict[str, int] = {}
_active: set[uuid.UUID] = set()  # task in esecuzione in questo processo
_worker_started = datetime.min.replace(tzinfo=UTC)  # aggiornato da start_worker


def _now() -> datetime:
    return datetime.now(UTC)


class Task(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    kind: str = Field(index=True, max_length=100)
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(default="queued", index=True, max_length=20)
    progress: int = 0
    detail: str | None = Field(default=None, max_length=300)  # fase attuale, scritta da tasks.report
    steps: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))  # fasi fatte, con l'ora
    error: str | None = None
    attempts: int = 0
    result: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    run_after: datetime = Field(default_factory=_now)
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now, index=True)  # attività recenti (P10)


_failure_hooks: list[Callable[[Any], None]] = []
_current: contextvars.ContextVar[uuid.UUID | None] = contextvars.ContextVar("task_corrente", default=None)
MAX_STEPS = 30


class TaskObserver(Protocol):
    """Chi guarda lavori e pianificazioni (il monitor, che `core` non importa: si registra con `set_observer`).
    `task` dà la funzione che riceve lo stato finale (`done`, `error`, `queued` = si riprova) e l'eccezione."""

    def task(self, kind: str, attempt: int) -> AbstractContextManager[Callable[[str, BaseException | None], None]]: ...

    def progress(self, percent: int) -> None: ...

    def periodic(self, name: str) -> AbstractContextManager[None]: ...


_observer: TaskObserver | None = None


def set_observer(observer: TaskObserver | None) -> None:
    global _observer
    _observer = observer


@contextlib.contextmanager
def _watched(open_: Callable[[TaskObserver], AbstractContextManager[Any]]) -> Iterator[Any]:
    """Il contesto dell'osservatore attorno a un lavoro: un suo guasto non cambia né ferma il lavoro, e le eccezioni
    del lavoro escono invariate. Senza osservatore (o se non si apre) dà None."""
    observer, watcher, value = _observer, None, None
    if observer is not None:
        try:
            watcher = open_(observer)
            value = watcher.__enter__()
        except Exception:  # noqa: BLE001 - il monitor non ferma mai un lavoro
            log.debug("Osservatore dei lavori non aperto", exc_info=True)
            watcher, value = None, None
    try:
        yield value
    except BaseException as exc:
        if watcher is not None:
            try:
                watcher.__exit__(type(exc), exc, exc.__traceback__)
            except Exception:  # noqa: BLE001
                log.debug("Osservatore dei lavori non chiuso", exc_info=True)
        raise
    if watcher is not None:
        try:
            watcher.__exit__(None, None, None)
        except Exception:  # noqa: BLE001
            log.debug("Osservatore dei lavori non chiuso", exc_info=True)


def _tell(fn: Callable[..., None] | None, *args: Any) -> None:
    """Chiamata all'osservatore che non solleva mai."""
    if fn is None:
        return
    try:
        fn(*args)
    except Exception:  # noqa: BLE001
        log.debug("Osservatore dei lavori non avvisato", exc_info=True)


def report(progress: int, detail: str) -> None:
    """Avanzamento del lavoro in corso (barra con i dettagli). Fuori da un task non fa nulla; mai un'eccezione.
    All'osservatore va solo la percentuale, mai il testo della fase."""
    task_id = _current.get()
    if task_id is None:
        return
    observer = _observer
    if observer is not None:
        _tell(lambda: observer.progress(max(0, min(99, int(progress)))))
    try:
        with Session(_engine()) as s:
            task = s.get(Task, task_id)
            if task is None:
                return
            task.progress, task.detail = max(0, min(99, int(progress))), detail[:300]
            task.steps = [*(task.steps or []), {"at": _now().isoformat(), "progress": task.progress,
                                                "detail": task.detail}][-MAX_STEPS:]
            task.updated_at = _now()
            s.add(task)
            s.commit()
    except Exception:  # noqa: BLE001 - l'avanzamento non deve mai fermare il lavoro
        logging.getLogger("searchjob").exception("Avanzamento del task")


def on_failure(fn: Callable[[Any], None]) -> None:
    """Chiamata quando un task finisce in errore (registro delle azioni): un guasto della funzione non conta."""
    if fn not in _failure_hooks:
        _failure_hooks.append(fn)


def register(kind: str, fn: Callable[[dict], dict], *, lane: str = DEFAULT_LANE,
             max_attempts: int = MAX_ATTEMPTS) -> None:
    """`max_attempts=1`: un errore di rete non rimette il task in coda (azioni con effetti fuori, come un invio)."""
    if lane not in LANES:
        raise ValueError(f"Corsia sconosciuta: {lane}")
    _registry[kind] = fn
    _lanes[kind] = lane
    _attempts[kind] = max(1, max_attempts)


def max_attempts_of(kind: str) -> int:
    return _attempts.get(kind, MAX_ATTEMPTS)


def lane_of(kind: str) -> str:
    return _lanes.get(kind, DEFAULT_LANE)


def is_registered(kind: str) -> bool:
    return kind in _registry


def _engine() -> Any:
    from searchjob.core.db import engine

    return engine


def submit(kind: str, payload: dict, *, delay: float = 0) -> Task:
    with Session(_engine()) as s:
        task = Task(kind=kind, payload=payload, run_after=_now() + timedelta(seconds=delay))
        s.add(task)
        s.commit()
        s.refresh(task)
        return task


def submit_debounced(kind: str, payload: dict, *, delay: float) -> Task:
    """Un solo task in coda per tipo e payload: se c'è già, la sua partenza si sposta di `delay` secondi."""
    with Session(_engine()) as s:
        queued = s.exec(select(Task).where(Task.kind == kind, Task.status == "queued")).all()
        task = next((t for t in queued if (t.payload or {}) == payload), None)
        if task is None:
            return submit(kind, payload, delay=delay)
        task.run_after, task.updated_at = _now() + timedelta(seconds=delay), _now()
        s.add(task)
        s.commit()
        s.refresh(task)
        return task


def requeue(task_id: uuid.UUID) -> Task | None:
    """«Riprova»: solo un task finito in errore, in un'unica UPDATE (mai uno in corso o già riuscito)."""
    with Session(_engine()) as s:
        result = s.exec(update(Task).where(col(Task.id) == task_id, col(Task.status) == "error")  # type: ignore[call-overload]
                        .values(status="queued", error=None, attempts=0, run_after=_now()))
        s.commit()
        if result.rowcount != 1:
            return None
        return s.get(Task, task_id)


def running_count(kind: str | None = None) -> int:
    """Task in esecuzione in questo momento (per un riavvio che non li interrompa), anche di un solo tipo."""
    with Session(_engine()) as s:
        query = select(Task.id).where(Task.status == "running")
        return len(s.exec(query.where(Task.kind == kind) if kind else query).all())


def prune_finished(days: int = 30) -> int:
    """Toglie i task conclusi da più di `days` giorni: l'elenco delle attività resta piccolo e veloce (P10)."""
    limit = _now() - timedelta(days=days)
    with Session(_engine()) as s:
        old = s.exec(select(Task).where(col(Task.status).not_in(("queued", "running")),
                                        col(Task.updated_at) < limit)).all()
        for task in old:
            s.delete(task)
        s.commit()
    return len(old)


def recover_interrupted() -> int:
    """All'avvio: i task rimasti «running» (processo fermato a metà) tornano in coda."""
    with Session(_engine()) as s:
        stuck = list(s.exec(select(Task).where(Task.status == "running")).all())
        for task in stuck:
            task.status, task.run_after, task.updated_at = "queued", _now(), _now()
            s.add(task)
        s.commit()
    return len(stuck)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _fail_stuck(s: Session, task: Task, message: str) -> bool:
    """Segna l'errore solo se il task è ancora com'era quando è stato letto (un thread può averlo appena preso
    o finito): UPDATE condizionato, come in `_claim`."""
    result = s.exec(update(Task).where(col(Task.id) == task.id, col(Task.status) == task.status,  # type: ignore[call-overload]
                                       col(Task.updated_at) == task.updated_at)
                    .values(status="error", error=f"{message} Premi «Riprova» per rimetterla in coda.",
                            updated_at=_now()))
    return bool(result.rowcount)


def recover_stuck() -> int:
    """Task che non partirebbero mai (tipo sconosciuto, in coda da ore, «running» senza nessun thread che li
    esegue) diventano «error» con un messaggio chiaro, così «Riprova» li rimette in coda."""
    now, count = _now(), 0
    with Session(_engine()) as s:
        for task in s.exec(select(Task).where(col(Task.status).in_(("queued", "running")))).all():
            if task.status == "running":
                if task.id in _active or _aware(task.updated_at) > now - ORPHAN_AFTER:
                    continue
                failed = _fail_stuck(s, task, "L'operazione si è interrotta senza risposta.")
            elif not is_registered(task.kind):
                failed = _fail_stuck(s, task, f"Operazione non disponibile in questa versione ({task.kind}).")
            # le ore si contano da quando i worker sono partiti: un PC spento la notte non fa scadere la coda
            elif max(_aware(task.run_after), _worker_started) < now - QUEUED_TOO_LONG:
                failed = _fail_stuck(s, task, "L'operazione è rimasta in coda per più di 6 ore senza partire.")
            else:
                continue
            count += failed
        s.commit()
    return count


def _claim(task_id: uuid.UUID) -> bool:
    """Prende il task in modo atomico: due thread non eseguono mai lo stesso task."""
    with Session(_engine()) as s:
        result = s.exec(update(Task).where(col(Task.id) == task_id, col(Task.status) == "queued")  # type: ignore[call-overload]
                        .values(status="running", attempts=Task.attempts + 1, updated_at=_now()))
        s.commit()
        return bool(result.rowcount)


def _run_one(task_id: uuid.UUID) -> bool:
    if not _claim(task_id):
        return False
    _active.add(task_id)
    try:
        _execute(task_id)
    finally:
        _active.discard(task_id)
    return True


def _log_failure(kind: str, task_id: uuid.UUID, exc: BaseException) -> None:
    """La prima riga nomina «/<tipo>», l'id del lavoro e il testo tecnico: «Indaga» (`actions`) legge solo la riga del
    proprio lavoro, mai quelle di altri utenti."""
    detail = redact(" ".join(str(exc).split()))[:300]
    log.error("Operazione /%s [%s] non riuscita: %s: %s\n%s", kind, task_id, type(exc).__name__, detail,
              redact(traceback.format_exc(limit=3)))


def _execute(task_id: uuid.UUID) -> None:
    with Session(_engine()) as s:
        task = s.get(Task, task_id)
        assert task is not None
        fn = _registry.get(task.kind)
        kind, attempt = task.kind, task.attempts
        with _watched(lambda observer: observer.task(kind, attempt)) as finish:
            caught: BaseException | None = None
            try:
                if fn is None:
                    raise RuntimeError(f"Tipo di operazione sconosciuto: {task.kind}")
                token = _current.set(task.id)
                try:
                    result = fn(dict(task.payload))
                finally:
                    _current.reset(token)
                s.refresh(task)  # le fasi scritte da report() durante il lavoro
                task.result, task.status, task.progress, task.detail = result, "done", 100, "Fatto"
                task.steps = [*(task.steps or []), {"at": _now().isoformat(), "progress": 100, "detail": "Fatto"}]
            except httpx.TransportError as exc:
                caught = exc
                if task.attempts < max_attempts_of(kind):
                    task.status = "queued"
                    task.run_after = _now() + timedelta(seconds=2**task.attempts)
                else:
                    task.status = "error"
                _log_failure(task.kind, task.id, exc)
                task.error = f"Errore di rete: {friendly(exc, ours=True)}"
            except Exception as exc:  # l'errore resta visibile all'utente con "Riprova"
                caught = exc
                _log_failure(task.kind, task.id, exc)
                task.status, task.error = "error", friendly(exc, ours=True)
            task.updated_at = _now()
            s.add(task)
            s.commit()
            _tell(finish, task.status, caught)  # stato salvato: «fatto», «errore» o «riprova»
        if task.status == "error":
            for hook in list(_failure_hooks):
                try:
                    hook(task)
                except Exception:  # noqa: BLE001 - il registro non cambia l'esito del task
                    logging.getLogger("searchjob").exception("Aggancio per i task non riusciti")


def run_pending(max_tasks: int | None = None, *, ignore_schedule: bool = False, lane: str | None = None) -> int:
    """Esegue i task in coda (di una sola corsia se indicata). Restituisce quanti ne ha eseguiti."""
    with Session(_engine()) as s:
        q = select(Task.id).where(Task.status == "queued")
        if not ignore_schedule:
            q = q.where(Task.run_after <= _now())
        if lane == DEFAULT_LANE:  # anche i tipi mai registrati: falliscono con un messaggio chiaro
            q = q.where(col(Task.kind).not_in([k for k, v in _lanes.items() if v != DEFAULT_LANE]))
        elif lane is not None:
            q = q.where(col(Task.kind).in_([k for k, v in _lanes.items() if v == lane]))
        ids = list(s.exec(q.order_by(Task.created_at)).all())  # type: ignore[arg-type]
    done = 0
    for task_id in ids:
        if max_tasks and done >= max_tasks:
            break
        done += _run_one(task_id)
    return done


_PERIODIC: list[Callable[[], None]] = []
PERIODIC_EVERY = 60.0


def register_periodic(fn: Callable[[], None]) -> None:
    """Funzione chiamata dal worker circa una volta al minuto (es. ricerca giornaliera)."""
    if fn not in _PERIODIC:
        _PERIODIC.append(fn)


def _periodic_watch(name: str) -> Callable[[TaskObserver], AbstractContextManager[None]]:
    return lambda observer: observer.periodic(name)


def run_periodic() -> None:
    for fn in list(_PERIODIC):
        try:
            with _watched(_periodic_watch(str(getattr(fn, "__name__", "")))):  # compare solo se fa qualcosa
                fn()
        except Exception:  # noqa: BLE001 - una pianificazione rotta non deve fermare il worker
            logging.getLogger("searchjob").exception("Pianificazione %s non riuscita", getattr(fn, "__name__", fn))


def start_worker(interval: float = 1.0, stop: threading.Event | None = None) -> list[threading.Thread]:
    """Un thread per corsia più uno per le pianificazioni e il recupero dei task bloccati."""
    global _worker_started
    _worker_started = _now()
    recover_interrupted()
    prune_finished()
    stop = stop or threading.Event()

    def lane_loop(lane: str) -> None:
        while not stop.is_set():
            try:
                if run_pending(max_tasks=1, lane=lane) == 0:
                    stop.wait(interval)
            except Exception:  # noqa: BLE001 - un errore imprevisto non deve fermare la corsia
                stop.wait(interval)

    def periodic_loop() -> None:
        while not stop.wait(PERIODIC_EVERY):  # primo giro dopo un minuto, non all'avvio
            try:
                recover_stuck()
            except Exception:  # noqa: BLE001 - il recupero riprova al giro successivo
                logging.getLogger("searchjob").exception("Recupero dei task bloccati")
            run_periodic()

    threads = [threading.Thread(target=lane_loop, args=(lane,), name=f"searchjob-{lane}", daemon=True)
               for lane in LANES]
    threads.append(threading.Thread(target=periodic_loop, name="searchjob-periodic", daemon=True))
    for thread in threads:
        thread.start()
    return threads
