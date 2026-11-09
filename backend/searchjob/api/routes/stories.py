"""Profilo → Storie STAR+R e scheda di riflessione dopo il colloquio (spec CV e colloqui §6)."""

import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import col, select

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.api.routes.applications import _owned_app
from searchjob.applications.models import InterviewDebrief
from searchjob.applications.stories import NoExperience, debrief, propose_stories
from searchjob.models import Message
from searchjob.profiles.models import get_owned_profile
from searchjob.profiles.stories import Story

router = APIRouter(tags=["stories"])


class StoryIn(BaseModel):
    titolo: str = ""
    situazione: str = ""
    compito: str = ""
    azione: str = ""
    risultato: str = ""
    riflessione: str = ""
    competenze: list[str] = []
    confermata: bool = False


class DebriefIn(BaseModel):
    domande: list[str] = []
    bene: str = ""
    migliorare: str = ""
    storie_usate: list[str] = []


def _owned_story(session: SessionDep, user: CurrentUser, story_id: uuid.UUID) -> Story:
    story = session.get(Story, story_id)
    if story is None:
        raise HTTPException(404, "Storia non trovata")
    get_owned_profile(session, user, story.profile_id)
    return story


@router.get("/profiles/{profile_id}/stories", response_model=list[Story])
def list_stories(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Story]:
    get_owned_profile(session, user, profile_id)
    return list(session.exec(select(Story).where(Story.profile_id == profile_id).order_by(col(Story.created_at))))


@router.post("/profiles/{profile_id}/stories/propose", response_model=list[Story])
def propose(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Story]:
    profile = get_owned_profile(session, user, profile_id)
    try:
        return propose_stories(session, profile)
    except NoExperience as exc:
        raise HTTPException(422, str(exc)) from None
    except AllModelsFailed as exc:
        raise HTTPException(502, f"AI non disponibile: {exc}"[:300]) from None


@router.post("/profiles/{profile_id}/stories", response_model=Story)
def create_story(profile_id: uuid.UUID, body: StoryIn, session: SessionDep, user: CurrentUser) -> Story:
    get_owned_profile(session, user, profile_id)
    story = Story(profile_id=profile_id, **body.model_dump())
    session.add(story)
    session.commit()
    session.refresh(story)
    return story


@router.put("/stories/{story_id}", response_model=Story)
def update_story(story_id: uuid.UUID, body: StoryIn, session: SessionDep, user: CurrentUser) -> Story:
    story = _owned_story(session, user, story_id)
    for key, value in body.model_dump().items():
        setattr(story, key, value)
    session.add(story)
    session.commit()
    session.refresh(story)
    return story


@router.delete("/stories/{story_id}", response_model=Message)
def delete_story(story_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    session.delete(_owned_story(session, user, story_id))
    session.commit()
    return Message(message="Storia eliminata")


@router.post("/applications/{application_id}/debrief", response_model=InterviewDebrief)
def add_debrief(application_id: uuid.UUID, body: DebriefIn, session: SessionDep, user: CurrentUser) -> InterviewDebrief:
    return debrief(session, _owned_app(session, user, application_id), body.model_dump())


@router.get("/applications/{application_id}/debrief", response_model=list[InterviewDebrief])
def list_debriefs(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[InterviewDebrief]:
    app = _owned_app(session, user, application_id)
    return list(session.exec(select(InterviewDebrief).where(InterviewDebrief.application_id == app.id)))
