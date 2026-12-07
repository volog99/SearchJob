"""Quanti annunci attivi ha letto ogni fonte (colonna «Ultima lettura» di Fonti)."""

import uuid

from fastapi import APIRouter
from sqlmodel import col, func, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.jobs.models import Job
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["sources"])


@router.get("/profiles/{profile_id}/sources/counts", response_model=dict[str, int])
def source_counts(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> dict[str, int]:
    profile = get_owned_profile(session, user, profile_id)
    rows = session.exec(select(Job.source_id, func.count()).where(
        Job.profile_id == profile.id, col(Job.active).is_(True), col(Job.source_id).is_not(None),
    ).group_by(col(Job.source_id))).all()
    return {str(source_id): n for source_id, n in rows}
