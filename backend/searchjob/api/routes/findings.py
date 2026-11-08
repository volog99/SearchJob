import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.checks.models import Finding
from searchjob.checks.rules import run_checks
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["findings"])


class StatusIn(BaseModel):
    status: Literal["aperta", "risolta", "ignorata"]


@router.get("/profiles/{profile_id}/findings", response_model=list[Finding])
def list_findings(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                  status: str | None = "aperta") -> list[Finding]:
    profile = get_owned_profile(session, user, profile_id)
    q = select(Finding).where(Finding.profile_id == profile.id)
    if status:
        q = q.where(Finding.status == status)
    return list(session.exec(q).all())


@router.post("/profiles/{profile_id}/findings/run", response_model=list[Finding])
def rerun(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Finding]:
    return run_checks(session, get_owned_profile(session, user, profile_id))


@router.post("/findings/{finding_id}/status", response_model=Finding)
def set_status(finding_id: uuid.UUID, body: StatusIn, session: SessionDep, user: CurrentUser) -> Finding:
    finding = session.get(Finding, finding_id)
    if finding is None:
        raise HTTPException(404, "Segnalazione non trovata")
    get_owned_profile(session, user, finding.profile_id)
    finding.status = body.status
    session.add(finding)
    session.commit()
    session.refresh(finding)
    return finding
