"""API della ricerca veloce: GET /profiles/{id}/search?q=… (solo i profili di chi chiede)."""

import uuid

from fastapi import APIRouter
from pydantic import BaseModel

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.profiles.models import get_owned_profile
from searchjob.quicksearch.service import search

router = APIRouter(tags=["quicksearch"])


class Hit(BaseModel):
    id: str
    title: str
    subtitle: str = ""


class QuickSearchOut(BaseModel):
    jobs: list[Hit]
    companies: list[Hit]
    contacts: list[Hit]


@router.get("/profiles/{profile_id}/search", response_model=QuickSearchOut)
def quick_search(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser, q: str = "") -> QuickSearchOut:
    profile = get_owned_profile(session, user, profile_id)
    return QuickSearchOut.model_validate(search(session, profile.id, q[:200]))
