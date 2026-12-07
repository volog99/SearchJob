"""Corsi per le lacune e proposti (spec Corsi gratuiti, funzioni utili §2.8): ricerca, proposte, corsi seguiti."""

import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, col, select

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.courses import suggest, summary
from searchjob.courses.models import CourseTaken
from searchjob.courses.search import CoursesOut, search
from searchjob.cv import quality
from searchjob.jobs import learning
from searchjob.profiles import Sheet, improvements
from searchjob.profiles.models import Profile, get_owned_profile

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


@router.get("/profiles/{profile_id}/courses/suggestions", response_model=suggest.SuggestOut)
def saved_suggestions(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> suggest.SuggestOut:
    """Proposte già trovate: nessuna ricerca."""
    return suggest.saved(session, get_owned_profile(session, user, profile_id))


@router.post("/profiles/{profile_id}/courses/suggest", response_model=suggest.SuggestOut)
def suggest_courses(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> suggest.SuggestOut:
    """«Proponi corsi»: una ricerca per ognuna delle prime 5 competenze che mancano."""
    return suggest.suggest(session, get_owned_profile(session, user, profile_id))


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


@router.post("/profiles/{profile_id}/courses/{course_id}/summary", response_model=dict[str, Any])
def summarize_course(profile_id: uuid.UUID, course_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> dict:
    """«Riassumi con l'AI»: solo al clic (costo mostrato prima), una volta sola per corso."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        return summary.summarize(session, profile, course_id)
    except LookupError:
        raise HTTPException(404, "Corso non trovato") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except AllModelsFailed:
        raise HTTPException(502, "AI non disponibile: apri il link del corso") from None


class ImprovementIdIn(BaseModel):
    id: str = Field(min_length=1, max_length=120)


@router.get("/profiles/{profile_id}/improvements", response_model=list[improvements.Improvement])
def list_improvements(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[improvements.Improvement]:
    """Suggerimenti del Profilo (F34): solo lettura, mai scritture nel profilo."""
    return _current_improvements(session, get_owned_profile(session, user, profile_id))


def _current_improvements(session: Session, profile: Profile) -> list[improvements.Improvement]:
    tips = quality.quality(Sheet.model_validate(profile.sheet or {}), None).suggestions
    return improvements.build(profile, learning.recurring_gaps(session, profile), tips)


@router.post("/profiles/{profile_id}/improvements/dismiss", response_model=dict[str, bool])
def dismiss_improvement(profile_id: uuid.UUID, body: ImprovementIdIn, session: SessionDep,
                        user: CurrentUser) -> dict[str, bool]:
    profile = get_owned_profile(session, user, profile_id)
    try:
        improvements.dismiss(session, profile, body.id, known=[i.id for i in _current_improvements(session, profile)])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    return {"ok": True}


@router.post("/profiles/{profile_id}/improvements/restore", response_model=dict[str, bool])
def restore_improvement(profile_id: uuid.UUID, body: ImprovementIdIn, session: SessionDep,
                        user: CurrentUser) -> dict[str, bool]:
    improvements.restore(session, get_owned_profile(session, user, profile_id), body.id)
    return {"ok": True}
