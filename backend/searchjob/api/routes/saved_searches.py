"""Annunci → ricerche salvate (spec otto funzioni §2.3): elenco con i nuovi, crea, rinomina/aggiorna, apri, elimina."""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, col, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.jobs.saved_search import SavedSearch, new_counts
from searchjob.models import Message
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["saved-searches"])
FILTER_KEYS = {"q", "luogo", "minuti", "remoto", "ral", "punteggio", "fonte", "mansione", "giorni"}
MAX_SEARCHES = 30


class SavedSearchIn(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=80)]
    filters: dict[str, Any] = {}


class SavedSearchPatch(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    filters: dict[str, Any] | None = None
    seen: bool = False  # aperta ora: i «nuovi» ripartono da zero


class SavedSearchOut(BaseModel):
    id: uuid.UUID
    name: str
    filters: dict[str, Any]
    new_count: int = 0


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
    return [SavedSearchOut(id=r.id, name=r.name, filters=r.filters, new_count=counts.get(r.id, 0)) for r in rows]


@router.post("/profiles/{profile_id}/saved-searches", response_model=SavedSearchOut)
def create_saved(profile_id: uuid.UUID, body: SavedSearchIn, session: SessionDep, user: CurrentUser) -> SavedSearchOut:
    profile = get_owned_profile(session, user, profile_id)
    existing = session.exec(select(SavedSearch).where(SavedSearch.profile_id == profile.id)).all()
    if len(existing) >= MAX_SEARCHES:
        raise HTTPException(status_code=400, detail=f"Al massimo {MAX_SEARCHES} ricerche salvate: eliminane una")
    row = SavedSearch(profile_id=profile.id, name=body.name.strip(), filters=_clean(body.filters),
                      position=len(existing))
    session.add(row)
    session.commit()
    return SavedSearchOut(id=row.id, name=row.name, filters=row.filters)


@router.patch("/profiles/{profile_id}/saved-searches/{search_id}", response_model=SavedSearchOut)
def update_saved(profile_id: uuid.UUID, search_id: uuid.UUID, body: SavedSearchPatch, session: SessionDep,
                 user: CurrentUser) -> SavedSearchOut:
    profile = get_owned_profile(session, user, profile_id)
    row = _owned(session, profile.id, search_id)
    if body.name is not None:
        row.name = body.name.strip()
    if body.filters is not None:
        row.filters = _clean(body.filters)
    if body.seen:
        row.last_seen_at = datetime.now(UTC)
    session.add(row)
    session.commit()
    return SavedSearchOut(id=row.id, name=row.name, filters=row.filters, new_count=new_counts(
        session, profile, [row]).get(row.id, 0))


@router.delete("/profiles/{profile_id}/saved-searches/{search_id}", response_model=Message)
def delete_saved(profile_id: uuid.UUID, search_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    profile = get_owned_profile(session, user, profile_id)
    session.delete(_owned(session, profile.id, search_id))
    session.commit()
    return Message(message="Ricerca eliminata")
