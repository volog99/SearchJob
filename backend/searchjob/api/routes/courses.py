"""Corsi gratuiti per le lacune (spec Corsi gratuiti): ricerca al clic e corsi seguiti."""

import uuid
from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlmodel import col, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.courses.models import CourseTaken
from searchjob.courses.search import CoursesOut, search
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["courses"])


class GapIn(BaseModel):
    gap: str = Field(min_length=1, max_length=120)


class TakenIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    url: str | None = Field(default=None, max_length=1000)
    started_on: date | None = None
    ended_on: date | None = None
    certificate: str | None = Field(default=None, max_length=200)


@router.post("/profiles/{profile_id}/courses/search", response_model=CoursesOut)
def search_courses(profile_id: uuid.UUID, body: GapIn, session: SessionDep, user: CurrentUser) -> CoursesOut:
    """Solo al clic: una ricerca web per lacuna (lacuna e regione, mai dati personali), poi 30 giorni in cache."""
    return search(session, get_owned_profile(session, user, profile_id), body.gap)


@router.get("/profiles/{profile_id}/courses/taken", response_model=list[CourseTaken])
def list_taken(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[CourseTaken]:
    profile = get_owned_profile(session, user, profile_id)
    return list(session.exec(select(CourseTaken).where(CourseTaken.profile_id == profile.id)
                             .order_by(col(CourseTaken.created_at).desc())).all())


@router.post("/profiles/{profile_id}/courses/taken", response_model=CourseTaken)
def mark_taken(profile_id: uuid.UUID, body: TakenIn, session: SessionDep, user: CurrentUser) -> CourseTaken:
    """«Segna come seguito»: entra nel registro delle attività di ricerca (spec Obblighi §3)."""
    profile = get_owned_profile(session, user, profile_id)
    taken = CourseTaken(profile_id=profile.id, **body.model_dump())
    session.add(taken)
    session.commit()
    session.refresh(taken)
    return taken
