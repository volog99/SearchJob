import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core.vault import VaultLocked, vault
from searchjob.profiles.answers import Answer, seed_from_sheet, upsert_answer
from searchjob.profiles.completeness import (
    ProfileCompletenessOut,
    Purpose,
    completeness,
)
from searchjob.profiles.contacts import Contacts
from searchjob.profiles.models import get_owned_profile
from searchjob.profiles.preferences import Preferences
from searchjob.profiles.protected import Category, get_category, set_category

router = APIRouter(tags=["profile-data"])


@router.get("/profiles/{profile_id}/preferences", response_model=Preferences)
def get_preferences(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Preferences:
    return Preferences.model_validate(get_owned_profile(session, user, profile_id).preferences or {})


@router.put("/profiles/{profile_id}/preferences", response_model=Preferences)
def put_preferences(profile_id: uuid.UUID, body: Preferences, session: SessionDep, user: CurrentUser) -> Preferences:
    profile = get_owned_profile(session, user, profile_id)
    stored = profile.preferences or {}
    profile.preferences = body.model_dump(mode="json")
    # i sostegni NASpI/ADI si cambiano solo dalla pagina Obblighi: «Azzera tutto» o una pagina vecchia non li tocca
    profile.preferences["sostegni"] = stored.get("sostegni", [])
    body = Preferences.model_validate(profile.preferences)
    session.add(profile)
    session.commit()
    return body


@router.get("/profiles/{profile_id}/completeness", response_model=ProfileCompletenessOut)
def get_completeness(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                     purpose: Purpose = "search") -> ProfileCompletenessOut:
    """Cosa manca per una ricerca o un CV: solo un avviso, nulla si blocca."""
    profile = get_owned_profile(session, user, profile_id)
    return completeness(profile.preferences, profile.sheet, purpose)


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


class ProtectedIn(BaseModel):
    categoria: Category | None = None


class ProtectedOut(BaseModel):
    categoria: str | None
    cassaforte_aperta: bool


@router.get("/profiles/{profile_id}/protected-category", response_model=ProtectedOut)
def get_protected(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> ProtectedOut:
    """Iscrizione L. 68/99: si legge solo con la cassaforte aperta (dato cifrato)."""
    get_owned_profile(session, user, profile_id)
    return ProtectedOut(categoria=get_category(profile_id), cassaforte_aperta=vault.is_unlocked)


@router.put("/profiles/{profile_id}/protected-category", response_model=ProtectedOut)
def put_protected(profile_id: uuid.UUID, body: ProtectedIn, session: SessionDep, user: CurrentUser) -> ProtectedOut:
    get_owned_profile(session, user, profile_id)
    try:
        set_category(profile_id, body.categoria)
    except VaultLocked:
        raise HTTPException(423, "Apri la cassaforte per salvare questo dato: è cifrato come i documenti") from None
    return ProtectedOut(categoria=get_category(profile_id), cassaforte_aperta=True)
