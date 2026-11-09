import uuid

from fastapi import APIRouter
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.models import Message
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
    profile = Profile(owner_id=user.id, name=body.name)
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return profile


@router.get("/{profile_id}", response_model=Profile)
def read_profile(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Profile:
    return get_owned_profile(session, user, profile_id)


@router.patch("/{profile_id}", response_model=Profile)
def update_profile(profile_id: uuid.UUID, body: ProfileUpdate, session: SessionDep, user: CurrentUser) -> Profile:
    profile = get_owned_profile(session, user, profile_id)
    profile.sqlmodel_update(body.model_dump(exclude_unset=True))
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return profile


@router.delete("/{profile_id}", response_model=Message)
def delete_profile(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    from searchjob.profiles.protected import set_category

    session.delete(get_owned_profile(session, user, profile_id))
    session.commit()
    set_category(profile_id, None)  # iscrizione L. 68/99 nella cassaforte: si cancella anche lei
    return Message(message="Profilo eliminato")
