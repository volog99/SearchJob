"""Indagine online su chi assume (spec indagine §4.5, §6.3): avvio, lettura, «Incolla il testo», eliminazione.
Solo il proprietario del profilo dell'annuncio (404 per gli altri). `POST` risponde sempre 200 con lo stato
(`in_attesa_conferma`, `in_corso`, `pronta`, `errore`): niente 409 se un lavoro è già in corso.

Questo strato compone i moduli: sceglie il backend di ricerca per azienda e agenzia (Tavily, Brave o ddgs) e lo
passa all'indagine; la persona resta sempre su ddgs (`inquiry.service.default_context`)."""

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.inquiry import service
from searchjob.inquiry.types import InquiryOut, SubjectKind
from searchjob.jobs.models import Job
from searchjob.jobs.websearch import get_backend
from searchjob.models import Message
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["inquiry"])
service.configure(search_backend=get_backend)

NO_JOB = "Annuncio non trovato"
NO_INQUIRY = "Nessuna indagine per questo annuncio"


class InquiryStartIn(BaseModel):
    include_person: bool = False  # la persona è spenta di serie
    refresh: bool = False  # «Aggiorna»: rifà la raccolta anche con prove recenti
    confirmed: bool = False  # «Avvia» dopo la stima del costo


class InquiryPasteIn(BaseModel):
    site: str = Field(min_length=1, max_length=255)
    url: str | None = Field(default=None, max_length=1000)
    text: str = Field(min_length=1, max_length=service.PASTE_MAX)
    subject: SubjectKind = "azienda"


def _owned_job(session: Session, user: Any, job_id: uuid.UUID) -> Job:
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(404, NO_JOB)
    get_owned_profile(session, user, job.profile_id)
    return job


@router.post("/jobs/{job_id}/inquiry", response_model=InquiryOut)
def start_inquiry(job_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                  body: InquiryStartIn | None = None) -> InquiryOut:
    _owned_job(session, user, job_id)
    body = body or InquiryStartIn()
    return service.start(session, job_id, include_person=body.include_person, refresh=body.refresh,
                         confirmed=body.confirmed)


@router.get("/jobs/{job_id}/inquiry", response_model=InquiryOut | None)
def read_inquiry(job_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> InquiryOut | None:
    _owned_job(session, user, job_id)
    return service.latest(session, job_id)


@router.post("/jobs/{job_id}/inquiry/paste", response_model=InquiryOut)
def paste_into_inquiry(job_id: uuid.UUID, body: InquiryPasteIn, session: SessionDep,
                       user: CurrentUser) -> InquiryOut:
    _owned_job(session, user, job_id)
    try:
        out = service.paste(session, job_id, site=body.site, url=body.url, text=body.text, kind=body.subject)
    except LookupError:
        raise HTTPException(404, service.NOT_IN_INQUIRY) from None
    except service.PasteNotAllowed as exc:
        raise HTTPException(400, str(exc)) from None
    if out is None:
        raise HTTPException(404, NO_INQUIRY)
    return out


@router.delete("/jobs/{job_id}/inquiry", response_model=Message)
def delete_inquiry(job_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    _owned_job(session, user, job_id)
    service.remove(session, job_id)
    return Message(message="Indagine eliminata")
