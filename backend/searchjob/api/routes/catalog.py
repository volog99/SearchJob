"""Cataloghi della selezione rapida e «Cerca con il sistema» (spec Selezione rapida §3–4)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from searchjob import catalog
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.catalog import system_search
from searchjob.catalog.registry import CatalogPage
from searchjob.catalog.system_search import CatalogSearchOutcome, CatalogSearchStatus
from searchjob.profiles.models import get_owned_profile

router = APIRouter(prefix="/catalog", tags=["catalog"])


class CatalogSystemSearchIn(BaseModel):
    q: str = Field(default="", max_length=200)
    profile_id: uuid.UUID | None = None


@router.get("/system-search/status", response_model=CatalogSearchStatus)
def system_search_status(session: SessionDep, _: CurrentUser) -> CatalogSearchStatus:
    return system_search.status(session)


@router.get("/{tipo}", response_model=CatalogPage)
def read_catalog(tipo: str, user: CurrentUser, q: str = "", limit: Annotated[int, Query(ge=1, le=200)] = 50,
                 provider: str | None = None) -> CatalogPage:
    """Voci del catalogo `tipo` che contengono `q` (senza accenti, anche nei sinonimi)."""
    try:
        return catalog.query(tipo, q, limit, filters={"provider": provider or ""}, admin=user.is_superuser)
    except KeyError:
        raise HTTPException(status_code=404, detail="Elenco non trovato") from None


@router.post("/{tipo}/system-search", response_model=CatalogSearchOutcome)
def run_system_search(tipo: str, body: CatalogSystemSearchIn, session: SessionDep,
                      user: CurrentUser) -> CatalogSearchOutcome:
    """Proposte da confermare: nulla viene attivato. Il profilo serve per il riassunto AI (dati mascherati)."""
    profile = get_owned_profile(session, user, body.profile_id) if body.profile_id else None
    try:
        return system_search.search(session, tipo, body.q, profile)
    except KeyError:
        raise HTTPException(status_code=404, detail="Elenco non trovato") from None
    except system_search.NotSearchable:
        raise HTTPException(status_code=400, detail="Per questo elenco la ricerca con il sistema non c'è") from None
