import uuid

from fastapi import APIRouter, HTTPException
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.profiles import auto_accept
from searchjob.profiles.models import Profile, get_owned_profile
from searchjob.profiles.proposals import (
    Proposal,
    ProposalHandled,
    accept_proposal,
    reject_proposal,
)

router = APIRouter(tags=["proposals"])


def _owned(session: SessionDep, user: CurrentUser, proposal_id: uuid.UUID) -> Proposal:
    proposal = session.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(404, "Proposta non trovata")
    get_owned_profile(session, user, proposal.profile_id)
    return proposal


@router.get("/profiles/{profile_id}/proposals", response_model=list[Proposal])
def list_proposals(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                   status: str | None = "in_attesa") -> list[Proposal]:
    profile = get_owned_profile(session, user, profile_id)
    q = select(Proposal).where(Proposal.profile_id == profile.id)
    if status:
        q = q.where(Proposal.status == status)
    return list(session.exec(q.order_by(Proposal.created_at)).all())  # type: ignore[arg-type]


@router.post("/proposals/{proposal_id}/accept", response_model=Profile)
def accept(proposal_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Profile:
    proposal = _owned(session, user, proposal_id)
    if proposal.status != "in_attesa":
        raise HTTPException(409, "Proposta già gestita")
    try:
        return accept_proposal(session, proposal)
    except ProposalHandled:
        raise HTTPException(409, "Proposta già gestita") from None


@router.post("/proposals/{proposal_id}/reject", response_model=Proposal)
def reject(proposal_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Proposal:
    proposal = _owned(session, user, proposal_id)
    try:
        reject_proposal(session, proposal)
    except ProposalHandled:
        raise HTTPException(409, "Proposta già gestita") from None
    return proposal


@router.post("/proposals/{proposal_id}/undo", response_model=Profile)
def undo(proposal_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Profile:
    """«Annulla» su un dato entrato da solo nella scheda."""
    proposal = _owned(session, user, proposal_id)
    if proposal.status != "automatica":
        raise HTTPException(409, "Si annullano solo i dati entrati da soli")
    return auto_accept.undo(session, proposal)
