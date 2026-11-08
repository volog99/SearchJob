import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, model_validator
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core import tasks
from searchjob.jobs import manual  # noqa: F401  (registra il task job.import)
from searchjob.jobs.models import Job, JobMatch
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["jobs"])


class JobIn(BaseModel):
    url: str | None = None
    text: str | None = None

    @model_validator(mode="after")
    def _one(self) -> JobIn:
        if not (self.url or (self.text or "").strip()):
            raise ValueError("Indica il link o incolla il testo dell'annuncio")
        return self


class JobWithMatch(BaseModel):
    job: Job
    match: JobMatch | None


class JobStatusIn(BaseModel):
    status: Literal["nuovo", "salvato", "scartato"]
    reason: str | None = None


@router.post("/profiles/{profile_id}/jobs", response_model=tasks.Task)
def add_job(profile_id: uuid.UUID, body: JobIn, session: SessionDep, user: CurrentUser) -> tasks.Task:
    profile = get_owned_profile(session, user, profile_id)
    return tasks.submit("job.import", {"profile_id": str(profile.id), "url": body.url, "text": body.text})


@router.get("/profiles/{profile_id}/jobs", response_model=list[JobWithMatch])
def list_jobs(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[JobWithMatch]:
    profile = get_owned_profile(session, user, profile_id)
    jobs = session.exec(select(Job).where(Job.profile_id == profile.id)).all()
    out = [JobWithMatch(job=j, match=session.get(JobMatch, j.id)) for j in jobs]
    return sorted(out, key=lambda x: -(x.match.score if x.match else -1))


@router.post("/jobs/{job_id}/status", response_model=JobMatch)
def set_job_status(job_id: uuid.UUID, body: JobStatusIn, session: SessionDep, user: CurrentUser) -> JobMatch:
    match = session.get(JobMatch, job_id)
    if match is None:
        raise HTTPException(404, "Annuncio non trovato")
    get_owned_profile(session, user, match.profile_id)
    match.status, match.discard_reason = body.status, body.reason
    session.add(match)
    session.commit()
    session.refresh(match)
    return match
