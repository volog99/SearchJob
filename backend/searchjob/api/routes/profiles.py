
import uuid

from fastapi import APIRouter
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.jobs.sources import default_sources
from searchjob.models import Message
from searchjob.profiles import delete as removal
from searchjob.profiles.delete import ProfileDeleteSummary
from searchjob.profiles.manual import initial_sheet
from searchjob.profiles.models import (
    Profile,
    ProfileCreate,
    ProfileUpdate,
    get_owned_profile,
)

router = APIRouter(prefix="/profiles", tags=["profiles"])


@router.get("/", response_model=list[Profile])
def list_profiles(session: SessionDep, user: CurrentUser) -> list[Profile]:
    return list(session.exec(select(Profile).where(Profile.owner_id == user.id)).all())


@router.post("/", response_model=Profile)
def create_profile(body: ProfileCreate, session: SessionDep, user: CurrentUser) -> Profile:
    removal.check_unique_name(session, user.id, body.name)
    profile = Profile(owner_id=user.id, name=body.name, sheet=initial_sheet(body.full_name))
    session.add(profile)
    session.flush()  # prima il profilo (chiave esterna), nella stessa transazione
    session.add_all(default_sources(profile.id))  # stesso commit: mai un profilo senza fonti; la GET legge soltanto
    session.commit()
    session.refresh(profile)
    return profile


@router.get("/{profile_id}", response_model=Profile)
def read_profile(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Profile:
    return get_owned_profile(session, user, profile_id)


@router.patch("/{profile_id}", response_model=Profile)
def update_profile(profile_id: uuid.UUID, body: ProfileUpdate, session: SessionDep, user: CurrentUser) -> Profile:
    profile = get_owned_profile(session, user, profile_id)
    if body.name is not None:
        removal.check_unique_name(session, profile.owner_id, body.name, exclude=profile.id)
    profile.sqlmodel_update(body.model_dump(exclude_unset=True))
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return profile


@router.get("/{profile_id}/delete-summary", response_model=ProfileDeleteSummary)
def delete_summary(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> ProfileDeleteSummary:
    """Quanti dati si perdono eliminando il profilo (annunci, candidature, documenti, contatti)."""
    return removal.summary(session, get_owned_profile(session, user, profile_id).id)


@router.delete("/{profile_id}", response_model=Message)
def delete_profile(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                   confirm: str | None = None) -> Message:
    """Elimina il profilo: `confirm` deve essere il suo nome (maiuscole e spazi ai lati ignorati)."""
    from searchjob.profiles.protected import set_category

    profile = get_owned_profile(session, user, profile_id)
    removal.delete_profile(session, profile, confirm)
    set_category(profile_id, None)  # iscrizione L. 68/99 nella cassaforte: si cancella anche lei
    return Message(message="Profilo eliminato")
