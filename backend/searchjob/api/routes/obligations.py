"""Obblighi NASpI/ADI, convocazioni e registro delle attività (spec Obblighi del disoccupato)."""

import uuid
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field
from sqlmodel import col, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core import clock
from searchjob.cv import html_to_pdf
from searchjob.jobs.geo import region_of
from searchjob.models import Message
from searchjob.obligations import journal as journal_mod
from searchjob.obligations import public_services, service
from searchjob.obligations.models import Summons
from searchjob.obligations.rules import ObligationDue
from searchjob.profiles import Preferences, Sheet, Support
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["obligations"])


class DoneIn(BaseModel):
    kind: Literal["naspi", "adi"]
    key: str = Field(max_length=40)
    due_on: date
    done_on: date | None = None


class SummonsIn(BaseModel):
    at: datetime  # ora scritta dall'utente: se senza fuso è ora italiana (regola 35)
    place: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=500)


@router.get("/profiles/{profile_id}/supports", response_model=list[Support])
def get_supports(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Support]:
    return Preferences.model_validate(get_owned_profile(session, user, profile_id).preferences or {}).sostegni


@router.put("/profiles/{profile_id}/supports", response_model=list[Support])
def put_supports(profile_id: uuid.UUID, body: list[Support], session: SessionDep, user: CurrentUser) -> list[Support]:
    """Solo i sostegni: le altre preferenze restano come sono."""
    profile = get_owned_profile(session, user, profile_id)
    prefs = dict(profile.preferences or {})
    prefs["sostegni"] = [s.model_dump(mode="json") for s in body]
    profile.preferences = prefs
    session.add(profile)
    session.commit()
    return body


@router.get("/profiles/{profile_id}/public-services", response_model=public_services.PublicServicesOut)
def get_public_services(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> public_services.PublicServicesOut:
    """Servizi pubblici e avvisi (T17): regione dal profilo o dal comune, età dalla data di nascita; tutto facoltativo."""
    basics = Sheet.model_validate(get_owned_profile(session, user, profile_id).sheet or {}).basics
    region = basics.location.region or region_of(basics.location.city)
    return public_services.services_for(region, basics.birthDate, clock.today_rome())


@router.get("/profiles/{profile_id}/obligations", response_model=list[ObligationDue])
def get_obligations(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[ObligationDue]:
    return service.calendar(session, get_owned_profile(session, user, profile_id))


@router.post("/profiles/{profile_id}/obligations/done", response_model=Message)
def mark_done(profile_id: uuid.UUID, body: DoneIn, session: SessionDep, user: CurrentUser) -> Message:
    profile = get_owned_profile(session, user, profile_id)
    service.mark_done(session, profile.id, body.kind, body.key, body.due_on, body.done_on)
    return Message(message="Segnato come fatto")


@router.post("/profiles/{profile_id}/obligations/undo", response_model=Message)
def undo_done(profile_id: uuid.UUID, body: DoneIn, session: SessionDep, user: CurrentUser) -> Message:
    profile = get_owned_profile(session, user, profile_id)
    service.undo_done(session, profile.id, body.kind, body.key, body.due_on)
    return Message(message="Annullato")


@router.get("/profiles/{profile_id}/summons", response_model=list[Summons])
def list_summons(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Summons]:
    profile = get_owned_profile(session, user, profile_id)
    return list(session.exec(select(Summons).where(Summons.profile_id == profile.id)
                             .order_by(col(Summons.at).desc())).all())


@router.post("/profiles/{profile_id}/summons", response_model=Summons)
def add_summons(profile_id: uuid.UUID, body: SummonsIn, session: SessionDep, user: CurrentUser) -> Summons:
    profile = get_owned_profile(session, user, profile_id)
    at = body.at if body.at.tzinfo else body.at.replace(tzinfo=clock.ROME)
    return service.add_summons(session, profile.id, at, body.place, body.note)


@router.post("/summons/{summons_id}/done", response_model=Summons)
def summons_done(summons_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Summons:
    s = session.get(Summons, summons_id)
    if s is None:
        raise HTTPException(404, "Convocazione non trovata")
    get_owned_profile(session, user, s.profile_id)
    s.done = not s.done
    session.add(s)
    session.commit()
    session.refresh(s)
    return s


@router.get("/profiles/{profile_id}/journal", response_model=list[journal_mod.JournalRow],
            responses={200: {"content": {"text/csv": {}, "application/pdf": {}}}})
def get_journal(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser, start: date | None = None,
                end: date | None = None, fmt: Literal["json", "csv", "pdf"] = "json",
                saved_jobs: bool = False) -> Response | list:
    """Registro delle attività di ricerca: l'export avviene solo su richiesta (spec Obblighi §5)."""
    profile = get_owned_profile(session, user, profile_id)
    first, last = journal_mod.default_period()
    start, end = start or first, end or last
    rows = journal_mod.journal(session, profile, start, end, saved_jobs=saved_jobs)
    if fmt == "json":
        return rows
    name = ((profile.sheet or {}).get("basics") or {}).get("name") or profile.name
    filename = f"registro-attivita-{start:%Y%m%d}-{end:%Y%m%d}"
    if fmt == "csv":
        return Response(journal_mod.export_csv(rows, name, start, end), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{filename}.csv"'})
    pdf = html_to_pdf(journal_mod.export_html(rows, name, start, end))
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}.pdf"'})
