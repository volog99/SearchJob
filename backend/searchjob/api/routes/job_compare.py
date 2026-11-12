"""Annunci → «Chiedi all'AI quale conviene» nel confronto (spec otto funzioni §2.4)."""

import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.jobs.compare import CompareError, CompareOut, compare_jobs
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["jobs"])


class CompareIn(BaseModel):
    job_ids: list[uuid.UUID] = Field(min_length=1, max_length=3)


@router.post("/profiles/{profile_id}/jobs/compare", response_model=CompareOut)
def compare(profile_id: uuid.UUID, body: CompareIn, session: SessionDep, user: CurrentUser) -> CompareOut:
    profile = get_owned_profile(session, user, profile_id)
    try:
        return compare_jobs(session, profile, body.job_ids)
    except CompareError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AllModelsFailed as exc:
        raise HTTPException(status_code=503, detail=f"Nessun modello AI disponibile: {exc}") from exc
