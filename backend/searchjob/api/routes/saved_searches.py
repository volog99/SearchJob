"""Annunci → ricerche salvate (spec otto funzioni §2.3): elenco con i nuovi, crea, rinomina/aggiorna, apri, elimina."""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, col, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.api.routes import search_estimate
from searchjob.core import tasks
from searchjob.jobs import search
from searchjob.jobs.saved_search import SavedSearch, new_counts
from searchjob.models import Message
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["saved-searches"])
FILTER_KEYS = {"q", "luogo", "minuti", "remoto", "ral", "punteggio", "fonte", "mansione", "giorni", "ruoli",
               "escludi", "contratto", "raggio"}
MAX_SEARCHES = 30
Frequency = Literal["manuale", "automatica", "giornaliera", "settimanale"]
FREQUENCIES = ("manuale", "automatica", "giornaliera", "settimanale")


class SavedSearchIn(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=80)]
    filters: dict[str, Any] = {}
    frequency: Frequency = "manuale"
    alert: bool = False


class SavedSearchPatch(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    filters: dict[str, Any] | None = None
    seen: bool = False  # aperta ora: i «nuovi» ripartono da zero
    frequency: Frequency | None = None
    alert: bool | None = None


class SavedSearchOut(BaseModel):
    id: uuid.UUID
    name: str
    filters: dict[str, Any]
    new_count: int = 0
    frequency: Frequency = "manuale"
    alert: bool = False
    last_run_at: datetime | None = None


def _out(row: SavedSearch, new_count: int = 0) -> SavedSearchOut:
    frequency: Frequency = row.frequency if row.frequency in FREQUENCIES else "manuale"  # type: ignore[assignment]
    return SavedSearchOut(id=row.id, name=row.name, filters=row.filters, new_count=new_count, frequency=frequency,
                          alert=row.alert, last_run_at=row.last_run_at)


def _clean(filters: dict[str, Any]) -> dict[str, Any]:
    """Solo i filtri noti e impostati, con valori semplici (niente oggetti annidati)."""
    return {k: v for k, v in filters.items()
            if k in FILTER_KEYS and v not in (None, "", False, 0) and isinstance(v, (str, int, float, bool))}


def _owned(session: Session, profile_id: uuid.UUID, search_id: uuid.UUID) -> SavedSearch:
    row = session.get(SavedSearch, search_id)
    if row is None or row.profile_id != profile_id:
        raise HTTPException(status_code=404, detail="Ricerca salvata non trovata")
    return row


@router.get("/profiles/{profile_id}/saved-searches", response_model=list[SavedSearchOut])
def list_saved(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[SavedSearchOut]:
    profile = get_owned_profile(session, user, profile_id)
    rows = list(session.exec(select(SavedSearch).where(SavedSearch.profile_id == profile.id)
                             .order_by(col(SavedSearch.position), col(SavedSearch.created_at))))
    counts = new_counts(session, profile, rows)
    return [_out(r, counts.get(r.id, 0)) for r in rows]


@router.post("/profiles/{profile_id}/saved-searches", response_model=SavedSearchOut)
def create_saved(profile_id: uuid.UUID, body: SavedSearchIn, session: SessionDep, user: CurrentUser) -> SavedSearchOut:
    profile = get_owned_profile(session, user, profile_id)
    existing = session.exec(select(SavedSearch).where(SavedSearch.profile_id == profile.id)).all()
    if len(existing) >= MAX_SEARCHES:
        raise HTTPException(status_code=400, detail=f"Al massimo {MAX_SEARCHES} ricerche salvate: eliminane una")
    row = SavedSearch(profile_id=profile.id, name=body.name.strip(), filters=_clean(body.filters),
                      position=len(existing), frequency=body.frequency,
                      alert=body.alert and body.frequency != "manuale")
    session.add(row)
    session.commit()
    return _out(row)


@router.patch("/profiles/{profile_id}/saved-searches/{search_id}", response_model=SavedSearchOut)
def update_saved(profile_id: uuid.UUID, search_id: uuid.UUID, body: SavedSearchPatch, session: SessionDep,
                 user: CurrentUser) -> SavedSearchOut:
    profile = get_owned_profile(session, user, profile_id)
    row = _owned(session, profile.id, search_id)
    if body.name is not None:
        row.name = body.name.strip()
    if body.filters is not None:
        row.filters = _clean(body.filters)
    if body.frequency is not None:
        row.frequency = body.frequency
    if body.alert is not None:
        row.alert = body.alert
    if row.frequency == "manuale":
        row.alert = False  # «solo a mano»: la lanci tu e vedi subito i risultati, niente avvisi
    if body.seen:
        row.last_seen_at = datetime.now(UTC)
    session.add(row)
    session.commit()
    return _out(row, new_counts(session, profile, [row]).get(row.id, 0))


@router.post("/profiles/{profile_id}/saved-searches/{search_id}/duplicate", response_model=SavedSearchOut)
def duplicate_saved(profile_id: uuid.UUID, search_id: uuid.UUID, session: SessionDep,
                    user: CurrentUser) -> SavedSearchOut:
    """«Duplica»: stessi filtri, «solo a mano» (la copia non si ripete da sola finché non lo decidi), nome «(copia)»."""
    profile = get_owned_profile(session, user, profile_id)
    source = _owned(session, profile.id, search_id)
    existing = session.exec(select(SavedSearch).where(SavedSearch.profile_id == profile.id)).all()
    if len(existing) >= MAX_SEARCHES:
        raise HTTPException(status_code=400, detail=f"Al massimo {MAX_SEARCHES} ricerche salvate: eliminane una")
    row = SavedSearch(profile_id=profile.id, name=f"{source.name[:73]} (copia)", filters=dict(source.filters or {}),
                      position=len(existing))
    session.add(row)
    session.commit()
    return _out(row)


@router.post("/profiles/{profile_id}/saved-searches/{search_id}/run", response_model=tasks.Task)
def run_saved(profile_id: uuid.UUID, search_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> tasks.Task:
    """«Ripeti»: una ricerca con le mansioni, il luogo, il raggio e i giorni di questa ricerca salvata."""
    profile = get_owned_profile(session, user, profile_id)
    row = _owned(session, profile.id, search_id)
    return search.submit_search(session, profile.id, row.id)


@router.delete("/profiles/{profile_id}/saved-searches/{search_id}", response_model=Message)
def delete_saved(profile_id: uuid.UUID, search_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    profile = get_owned_profile(session, user, profile_id)
    session.delete(_owned(session, profile.id, search_id))
    session.commit()
    return Message(message="Ricerca eliminata")


router.include_router(search_estimate.router)  # stima ed eventi della ricerca: si registrano insieme
