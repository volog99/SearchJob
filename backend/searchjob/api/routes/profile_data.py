import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core.vault import VaultLocked, vault
from searchjob.models import Message
from searchjob.profiles import Preferences
from searchjob.profiles.answers import (
    Answer,
    confirm_alias,
    seed_from_sheet,
    suggest_alias,
    upsert_answer,
)
from searchjob.profiles.completeness import (
    ProfileCompletenessOut,
    Purpose,
    completeness,
)
from searchjob.profiles.contacts import Contacts
from searchjob.profiles.models import get_owned_profile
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


class AliasSuggestionOut(BaseModel):
    pending_id: uuid.UUID  # la domanda nuova, senza risposta
    answer_id: uuid.UUID  # la risposta della banca proposta
    question: str  # la formulazione che ha già la risposta
    answer: str


@router.get("/profiles/{profile_id}/answers/suggestions", response_model=list[AliasSuggestionOut])
def list_alias_suggestions(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[AliasSuggestionOut]:
    """Per le domande nuove, la risposta con la formulazione più vicina: non vale finché il capo non conferma."""
    profile = get_owned_profile(session, user, profile_id)
    pending = session.exec(select(Answer).where(Answer.profile_id == profile.id, Answer.pending == True)).all()  # noqa: E712
    return [AliasSuggestionOut(pending_id=p.id, answer_id=a.id, question=a.question, answer=a.answer)
            for p in pending if (a := suggest_alias(session, profile.id, p.question))]


class AliasIn(BaseModel):
    answer_id: uuid.UUID


@router.post("/profiles/{profile_id}/answers/{pending_id}/alias", response_model=Message)
def save_alias(profile_id: uuid.UUID, pending_id: uuid.UUID, body: AliasIn, session: SessionDep,
               user: CurrentUser) -> Message:
    """«È la stessa domanda»: da qui la risposta vale anche per questa formulazione."""
    profile = get_owned_profile(session, user, profile_id)
    item = session.get(Answer, pending_id)
    if item is None or item.profile_id != profile.id or not item.pending:
        raise HTTPException(404, "Domanda non trovata")
    if confirm_alias(session, profile.id, item.question, body.answer_id) is None:
        raise HTTPException(404, "Risposta non trovata")
    session.delete(item)
    session.commit()
    return Message(message="Risposta collegata")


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
