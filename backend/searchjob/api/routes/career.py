"""Carriera (spec connettori e carriera §2.4-2.5): ruoli vicini da ESCO in locale e revisione del profilo LinkedIn."""

import uuid

from fastapi import APIRouter, HTTPException, Query

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.jobs.related_roles import RelatedRoles, related_roles
from searchjob.profiles.linkedin_review import (
    LinkedInIn,
    LinkedInReview,
    NothingToReview,
    review,
)
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["career"])


@router.get("/profiles/{profile_id}/related-roles", response_model=RelatedRoles)
def get_related_roles(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                      role: str | None = Query(default=None, max_length=120)) -> RelatedRoles:
    """Mestieri vicini alla mansione del profilo (o a `role`), con competenze in comune e mancanti."""
    return related_roles(get_owned_profile(session, user, profile_id), role)


@router.post("/profiles/{profile_id}/linkedin-review", response_model=LinkedInReview)
def linkedin_review(profile_id: uuid.UUID, body: LinkedInIn, session: SessionDep, user: CurrentUser) -> LinkedInReview:
    profile = get_owned_profile(session, user, profile_id)
    try:
        return review(session, profile, body)
    except NothingToReview as exc:
        raise HTTPException(422, str(exc)) from None
    except AllModelsFailed as exc:
        raise HTTPException(502, f"AI non disponibile: {exc}"[:300]) from None
