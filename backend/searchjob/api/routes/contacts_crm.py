"""Contatti come CRM (spec connettori e carriera §2.6): «Chi conosco in questa azienda» nella scheda dell'annuncio
e bozza di richiesta di segnalazione. L'invio resta all'utente (`POST /contacts/{id}/email`)."""

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.api.routes.contacts import ContactDraftOut, owned_contact
from searchjob.contacts.service import title
from searchjob.jobs.models import Job
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["contacts"])


class KnownContact(BaseModel):
    id: uuid.UUID
    title: str
    role: str | None
    company_name: str | None
    email: str | None
    email_bounced: bool
    tie_strength: int | None
    last_contact: datetime | None
    origin: str = "manuale"  # «linkedin»: dalla rete importata (segno «Rete LinkedIn»)
    linkedin_url: str | None = None  # per scrivergli su LinkedIn quando manca l'email


class ReferralDraftIn(BaseModel):
    job_id: uuid.UUID


def _job(session: Session, profile_id: uuid.UUID, job_id: uuid.UUID) -> Job:
    job = session.get(Job, job_id)
    if job is None or job.profile_id != profile_id:
        raise HTTPException(404, "Annuncio non trovato")
    return job


@router.get("/profiles/{profile_id}/jobs/{job_id}/known-contacts", response_model=list[KnownContact])
def known_contacts(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep,
                   user: CurrentUser) -> list[KnownContact]:
    from searchjob.contacts.crm import known_at

    profile = get_owned_profile(session, user, profile_id)
    job = _job(session, profile.id, job_id)
    return [KnownContact(id=c.id, title=title(c), role=c.role, company_name=c.company_name, email=c.email,
                         email_bounced=c.email_bounced, tie_strength=c.tie_strength, last_contact=last,
                         origin=c.origin, linkedin_url=c.linkedin_url)
            for c, last in known_at(session, profile.id, (job.data or {}).get("company"))]


@router.post("/contacts/{contact_id}/referral-draft", response_model=ContactDraftOut)
def referral_draft(contact_id: uuid.UUID, body: ReferralDraftIn, session: SessionDep,
                   user: CurrentUser) -> ContactDraftOut:
    from searchjob.ai.runner import AllModelsFailed
    from searchjob.contacts.actions import ActionError
    from searchjob.contacts.crm import referral_draft as draft

    contact, profile = owned_contact(session, user, contact_id)
    job = _job(session, profile.id, body.job_id)
    try:
        return ContactDraftOut(text=draft(session, profile, contact, job))
    except ActionError as exc:
        raise HTTPException(exc.status, str(exc)) from None
    except AllModelsFailed:
        raise HTTPException(502, "AI non disponibile: scrivi il testo a mano") from None
