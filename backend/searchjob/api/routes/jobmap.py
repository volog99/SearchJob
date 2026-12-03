"""API della mappa degli annunci: GET /profiles/{id}/map (solo i profili di chi chiede)."""

import uuid

from fastapi import APIRouter

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.jobmap.service import MapOut, map_points
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["jobmap"])


@router.get("/profiles/{profile_id}/map", response_model=MapOut)
def job_map(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> MapOut:
    """Annunci e aziende con coordinate e minuti di tragitto già calcolati: nessuna richiesta di rete."""
    return map_points(session, get_owned_profile(session, user, profile_id))
