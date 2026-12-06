"""Nuova ricerca: la stima «≈ N annunci» (F13) e gli eventi della ricerca per fonte, in diretta (F16).

La stima conta sui dati già raccolti, con gli stessi filtri degli Annunci (`jobs/saved_filters.py`): non chiama
nessuna fonte e non usa l'AI. Gli eventi li scrive la ricerca (`jobs/search.py`, `SearchRun.events`) e qui si leggono
a flusso (SSE), con la ripresa da `Last-Event-ID`; ogni ricerca ha i suoi, solo del proprio profilo.
"""

import uuid
from collections.abc import AsyncIterable
from datetime import UTC, datetime
from typing import Annotated, Any

import anyio
from fastapi import APIRouter, Depends, Header
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel
from sqlmodel import Session, col, func, select

from searchjob.api.deps import CurrentUser, SessionDep, TokenDep, get_current_user
from searchjob.core.db import engine
from searchjob.jobs.models import SearchRun, Source
from searchjob.jobs.saved_filters import matches
from searchjob.jobs.saved_search import usable_rows
from searchjob.profiles.models import get_owned_profile

router = APIRouter()  # i tag arrivano da saved_searches, che lo include: due volte darebbero metodi doppi nel client

POLL_SECONDS = 0.5
STREAM_SECONDS = 25.0  # il flusso si chiude da solo: il client si ricollega con `Last-Event-ID`


_TEXT = ("q", "ruoli", "escludi", "contratto", "luogo", "fonte", "mansione")
_NUMBERS = ("ral", "minuti", "punteggio", "giorni")


def clean_filters(raw: dict[str, Any]) -> dict[str, Any]:
    """Solo le chiavi note e del tipo giusto: un valore sbagliato («ral»: «abc») si ignora, mai un errore."""
    out: dict[str, Any] = {}
    for key, value in raw.items():
        if key in _TEXT and isinstance(value, str):
            out[key] = value
        elif key in _NUMBERS and isinstance(value, (int, float)) and not isinstance(value, bool):
            out[key] = value
        elif key == "remoto" and isinstance(value, bool):
            out[key] = value
    return out


class EstimateIn(BaseModel):
    filters: dict[str, Any] = {}


class EstimateOut(BaseModel):
    count: int  # annunci già raccolti che passano i filtri
    total: int  # annunci già raccolti (validi)
    sources: int  # fonti attive che la ricerca leggerà


@router.post("/profiles/{profile_id}/search-estimate", response_model=EstimateOut)
def search_estimate(profile_id: uuid.UUID, body: EstimateIn, session: SessionDep, user: CurrentUser) -> EstimateOut:
    """«≈ N annunci»: con ogni filtro vuoto contano tutti quelli raccolti; senza annunci raccolti, zero e zero."""
    profile = get_owned_profile(session, user, profile_id)
    rows = usable_rows(session, profile)
    now = datetime.now(UTC)
    filters = clean_filters(body.filters)
    count = sum(1 for r in rows if matches(r, filters, now))
    sources = session.exec(select(func.count()).select_from(Source).where(
        Source.profile_id == profile.id, col(Source.status) == "attiva")).one()
    return EstimateOut(count=count, total=len(rows), sources=sources)


class SearchEventOut(BaseModel):
    """Un evento di una fonte: risposta (con il numero), errore, nuovo tentativo, da configurare, fermata."""
    run_id: uuid.UUID
    seq: int
    source: str
    state: str
    count: int | None = None
    message: str | None = None
    at: datetime


def _owner_check(profile_id: uuid.UUID, token: TokenDep) -> None:
    """Prima del flusso: 401 o 404 come ogni altra rotta. Sessione propria chiusa subito: il flusso non tiene aperta
    una sessione del database per 25 secondi."""
    with Session(engine) as session:
        get_owned_profile(session, get_current_user(session, token), profile_id)


def _latest(profile_id: uuid.UUID) -> tuple[uuid.UUID | None, list[dict[str, Any]], str | None]:
    with Session(engine) as session:
        run = session.exec(select(SearchRun).where(SearchRun.profile_id == profile_id)
                           .order_by(col(SearchRun.started_at).desc())).first()
        return (run.id, list(run.events or []), run.status) if run else (None, [], None)


def _resume(last_event_id: str | None) -> tuple[str | None, int]:
    """«<ricerca>:<numero>» → (ricerca, numero); un valore illeggibile riparte da capo."""
    try:
        run, _, seq = (last_event_id or "").rpartition(":")
        return (run, int(seq)) if run else (None, 0)
    except ValueError:
        return None, 0


@router.get("/profiles/{profile_id}/search/events", response_class=EventSourceResponse,
            dependencies=[Depends(_owner_check)])
async def search_events(profile_id: uuid.UUID,
                        last_event_id: Annotated[str | None, Header()] = None) -> AsyncIterable[SearchEventOut]:
    deadline = anyio.current_time() + STREAM_SECONDS
    run_seen, sent = _resume(last_event_id)
    while True:
        run_id, events, status = await anyio.to_thread.run_sync(_latest, profile_id)
        watching = run_id is not None and (status == "in_corso" or str(run_id) == run_seen)
        if watching and run_id is not None:
            if str(run_id) != run_seen:
                run_seen, sent = str(run_id), 0
            for event in events[sent:]:
                sent = int(event["seq"])
                yield ServerSentEvent(  # type: ignore[misc]
                    event="evento", id=f"{run_id}:{sent}",
                    data=SearchEventOut.model_validate({"run_id": run_id} | {
                        k: event.get(k) for k in ("seq", "source", "state", "count", "message", "at")}))
            if status != "in_corso":
                yield ServerSentEvent(event="fine", data={})  # type: ignore[misc]
                return
        if anyio.current_time() >= deadline:
            return
        await anyio.sleep(POLL_SECONDS)
