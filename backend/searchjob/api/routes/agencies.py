"""Agenzie per il lavoro (R10a, F45): iscrizione, referente, richiamo."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.companies.agency import AgencyOut, to_out, today
from searchjob.companies.dedup import normalize_name
from searchjob.companies.models import AgencyEnrollment
from searchjob.companies.overview import find_or_create
from searchjob.contacts.models import Contact, ContactEvent
from searchjob.models import Message
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["agencies"])


class AgencyIn(BaseModel):
    name: str
    enrolled_on: date | None = None
    enrolled_how: str | None = Field(default=None, max_length=300)
    referent_contact_id: uuid.UUID | None = None
    last_call_on: date | None = None
    recall_every_days: int = Field(default=14, ge=1, le=365)
    missions: str | None = Field(default=None, max_length=1000)
    notes: str | None = Field(default=None, max_length=2000)


class AgencyPatch(BaseModel):
    enrolled_on: date | None = None
    enrolled_how: str | None = Field(default=None, max_length=300)
    referent_contact_id: uuid.UUID | None = None
    last_call_on: date | None = None
    recall_every_days: int | None = Field(default=None, ge=1, le=365)
    missions: str | None = Field(default=None, max_length=1000)
    notes: str | None = Field(default=None, max_length=2000)


def _referent(session: Session, profile_id: uuid.UUID, contact_id: uuid.UUID | None) -> None:
    if contact_id is None:
        return
    contact = session.get(Contact, contact_id)
    if contact is None or contact.profile_id != profile_id:
        raise HTTPException(422, "Il referente non è tra i tuoi contatti")


def _owned(session: Session, user: Any, agency_id: uuid.UUID) -> AgencyEnrollment:
    row = session.get(AgencyEnrollment, agency_id)
    if row is None:
        raise HTTPException(404, "Agenzia non trovata")
    get_owned_profile(session, user, row.profile_id)
    return row


@router.post("/profiles/{profile_id}/agencies", response_model=AgencyOut)
def enroll(profile_id: uuid.UUID, body: AgencyIn, session: SessionDep, user: CurrentUser) -> AgencyOut:
    profile = get_owned_profile(session, user, profile_id)
    if not normalize_name(body.name):
        raise HTTPException(422, "Scrivi il nome dell'agenzia")
    _referent(session, profile.id, body.referent_contact_id)
    company = find_or_create(session, profile.id, body.name)
    if session.exec(select(AgencyEnrollment).where(AgencyEnrollment.company_id == company.id)).first():
        raise HTTPException(409, "Sei già iscritto a questa agenzia: modifica quella")
    row = AgencyEnrollment(profile_id=profile.id, company_id=company.id, **body.model_dump(exclude={"name"}))
    session.add(row)
    session.commit()
    session.refresh(row)
    return to_out(row, datetime.now(UTC))


@router.patch("/agencies/{agency_id}", response_model=AgencyOut)
def edit(agency_id: uuid.UUID, body: AgencyPatch, session: SessionDep, user: CurrentUser) -> AgencyOut:
    row = _owned(session, user, agency_id)
    changes = body.model_dump(exclude_unset=True)
    if "recall_every_days" in changes and changes["recall_every_days"] is None:
        changes.pop("recall_every_days")  # il richiamo ha sempre un intervallo
    _referent(session, row.profile_id, changes.get("referent_contact_id"))
    for key, value in changes.items():
        setattr(row, key, value)
    session.add(row)
    session.commit()
    session.refresh(row)
    return to_out(row, datetime.now(UTC))


@router.post("/agencies/{agency_id}/called", response_model=AgencyOut)
def called_today(agency_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> AgencyOut:
    """«Ho chiamato oggi»: sposta il richiamo e, se c'è un referente, lo scrive nella sua cronologia."""
    row = _owned(session, user, agency_id)
    now = datetime.now(UTC)
    row.last_call_on = today(now)
    session.add(row)
    if row.referent_contact_id and session.get(Contact, row.referent_contact_id):
        session.add(ContactEvent(contact_id=row.referent_contact_id, kind="chiamata", at=now,
                                 summary="Telefonata segnata da te"))
    session.commit()
    session.refresh(row)
    return to_out(row, now)


@router.delete("/agencies/{agency_id}", response_model=Message)
def leave(agency_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    session.delete(_owned(session, user, agency_id))
    session.commit()
    return Message(message="Iscrizione tolta")
