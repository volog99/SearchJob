"""Monitor in tempo reale (solo amministratore): flusso SSE delle voci del buffer e stato in alto.

Il flusso non tiene sessioni del database: il permesso si controlla con una sessione che si chiude prima del primo
evento, e il flusso finisce da solo dopo `STREAM_SECONDS` per non trattenere lo spegnimento del server (il client
si ricollega con `Last-Event-ID`).
"""

import threading
import time
from collections.abc import AsyncIterable
from typing import Annotated, Literal

import anyio
import httpx
from fastapi import APIRouter, Depends, Header
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel
from sqlmodel import Session, col, func, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.ai.providers.base import ProviderError
from searchjob.ai.providers.openai_compat import OpenAICompatProvider
from searchjob.api.deps import (
    SessionDep,
    TokenDep,
    get_current_active_superuser,
    get_current_user,
)
from searchjob.catalog.providers import default_url
from searchjob.core import browser
from searchjob.core.db import engine
from searchjob.core.tasks import Task
from searchjob.monitor import MonitorEntry, since

router = APIRouter(prefix="/monitor", tags=["monitor"])

POLL_SECONDS = 0.5
STREAM_SECONDS = 25.0
RECHECK_SECONDS = 5.0  # ogni quanto il flusso aperto ricontrolla il permesso
PROBE_SECONDS = 1.0  # tempo massimo per l'elenco dei modelli di un collegamento locale
OLLAMA_MEMORY_SECONDS = 10.0

OllamaState = Literal["attivo", "spento", "non_collegato"]


class MonitorStatus(BaseModel):
    ollama: OllamaState
    browser_in_use: bool
    queued: int
    running: int


def _stream_admin(token: TokenDep) -> None:
    """Solo l'amministratore. Sessione propria chiusa subito: `AdminUser` la terrebbe aperta per tutto il flusso."""
    with Session(engine) as session:
        get_current_active_superuser(get_current_user(session, token))


def _still_admin(token: str) -> bool:
    """Ricontrollo durante il flusso (amministratore tolto, utente disattivato, password cambiata), con una sessione
    breve chiusa subito. Anche un database che non risponde chiude il flusso: il client si ricollega e riprova."""
    try:
        _stream_admin(token)
        return True
    except Exception:  # noqa: BLE001 - 401/403 o lettura non riuscita: il flusso non continua
        return False


@router.get("/stream", response_class=EventSourceResponse, dependencies=[Depends(_stream_admin)])
async def monitor_stream(token: TokenDep,
                         last_event_id: Annotated[str | None, Header()] = None) -> AsyncIterable[MonitorEntry]:
    # L'annotazione documenta le voci (`MonitorEntry` nel client generato); ognuna esce dentro un `ServerSentEvent` con
    # `id` (per la ripresa) ed `event`: «evento», oppure «azzera» quando la vista del client va rifatta da capo.
    deadline = anyio.current_time() + STREAM_SECONDS
    recheck_at = anyio.current_time() + RECHECK_SECONDS
    last = last_event_id
    while True:
        if anyio.current_time() >= recheck_at:
            if not await anyio.to_thread.run_sync(_still_admin, token):
                return  # permesso non più valido: il client si ricollega e riceve 401 o 403
            recheck_at = anyio.current_time() + RECHECK_SECONDS
        reset, entries = await anyio.to_thread.run_sync(since, last)
        if reset:
            yield ServerSentEvent(event="azzera", data={})  # type: ignore[misc]
            last = None
        for entry in entries:
            yield ServerSentEvent(event="evento", id=entry.id, data=entry)  # type: ignore[misc]
            last = entry.id
        if anyio.current_time() >= deadline:
            return
        await anyio.sleep(POLL_SECONDS)


_memory_lock = threading.Lock()
_memory: tuple[float, OllamaState] | None = None


def forget_ollama() -> None:
    """Dimentica lo stato ricordato di Ollama (test)."""
    global _memory
    with _memory_lock:
        _memory = None


def _probe_client() -> httpx.Client:
    return httpx.Client(timeout=PROBE_SECONDS)


def _answers(conn: ProviderConnection) -> bool:
    """Il server locale risponde all'elenco dei modelli (anche con un rifiuto: è acceso)."""
    try:
        with _probe_client() as client:
            OpenAICompatProvider(conn.base_url or default_url(conn.provider) or "", None, is_local=True,
                                 name=conn.provider, client=client).list_models()
        return True
    except ProviderError as exc:
        return exc.kind != "unavailable"
    except Exception:  # noqa: BLE001 - indirizzo strano o risposta illeggibile: per il monitor è spento
        return False


def _ollama(session: Session) -> OllamaState:
    global _memory
    with _memory_lock:
        if _memory is not None and time.monotonic() - _memory[0] < OLLAMA_MEMORY_SECONDS:
            return _memory[1]
    local = [c for c in session.exec(select(ProviderConnection)).all() if runner.is_local(c)]
    state: OllamaState = "non_collegato"
    if local:
        state = "attivo" if any(_answers(c) for c in local) else "spento"
    with _memory_lock:
        _memory = (time.monotonic(), state)
    return state


@router.get("/status", response_model=MonitorStatus, dependencies=[Depends(get_current_active_superuser)])
def monitor_status(session: SessionDep) -> MonitorStatus:
    rows = session.exec(select(Task.status, func.count()).where(col(Task.status).in_(("queued", "running")))
                        .group_by(Task.status)).all()
    counts = dict(rows)
    return MonitorStatus(ollama=_ollama(session), browser_in_use=browser.in_use() > 0,
                         queued=counts.get("queued", 0), running=counts.get("running", 0))
