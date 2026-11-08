import uuid

from fastapi import APIRouter
from pydantic import BaseModel
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.profiles.answers import Answer, seed_from_sheet, upsert_answer
from searchjob.profiles.contacts import Contacts
from searchjob.profiles.models import get_owned_profile
from searchjob.profiles.preferences import Preferences

router = APIRouter(tags=["profile-data"])


@router.get("/profiles/{profile_id}/preferences", response_model=Preferences)
def get_preferences(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Preferences:
    return Preferences.model_validate(get_owned_profile(session, user, profile_id).preferences or {})


@router.put("/profiles/{profile_id}/preferences", response_model=Preferences)
def put_preferences(profile_id: uuid.UUID, body: Preferences, session: SessionDep, user: CurrentUser) -> Preferences:
    profile = get_owned_profile(session, user, profile_id)
    profile.preferences = body.model_dump(mode="json")
    session.add(profile)
    session.commit()
    return body


@router.get("/profiles/{profile_id}/contacts", response_model=Contacts)
def get_contacts(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Contacts:
    return Contacts.model_validate(get_owned_profile(session, user, profile_id).contacts or {})


@router.put("/profiles/{profile_id}/contacts", response_model=Contacts)
def put_contacts(profile_id: uuid.UUID, body: Contacts, session: SessionDep, user: CurrentUser) -> Contacts:
    profile = get_owned_profile(session, user, profile_id)
    profile.contacts = body.model_dump(mode="json", exclude_none=True)
    session.add(profile)
    session.commit()
    return body


class AnswerIn(BaseModel):
    question: str
    answer: str


@router.get("/profiles/{profile_id}/answers", response_model=list[Answer])
def list_answers(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Answer]:
    profile = get_owned_profile(session, user, profile_id)
    seed_from_sheet(session, profile)
    return list(session.exec(select(Answer).where(Answer.profile_id == profile.id)
                             .order_by(Answer.pending.desc(), Answer.question)).all())  # type: ignore[attr-defined]


@router.post("/profiles/{profile_id}/answers", response_model=Answer)
def save_answer(profile_id: uuid.UUID, body: AnswerIn, session: SessionDep, user: CurrentUser) -> Answer:
    profile = get_owned_profile(session, user, profile_id)
    return upsert_answer(session, profile.id, body.question, body.answer)
