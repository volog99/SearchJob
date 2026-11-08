import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core.vault import VaultLocked
from searchjob.cv.models import GeneratedCV
from searchjob.cv.render import generate_cv
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["cv"])


class CvIn(BaseModel):
    style: Literal["moderno", "europass"] = "moderno"
    lang: Literal["it", "en"] = "it"


@router.post("/profiles/{profile_id}/cv", response_model=GeneratedCV)
def create_cv(profile_id: uuid.UUID, body: CvIn, session: SessionDep, user: CurrentUser) -> GeneratedCV:
    profile = get_owned_profile(session, user, profile_id)
    try:
        return generate_cv(session, profile, body.style, body.lang)
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per generare il CV")


@router.get("/profiles/{profile_id}/cv", response_model=list[GeneratedCV])
def list_cv(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[GeneratedCV]:
    profile = get_owned_profile(session, user, profile_id)
    return list(session.exec(select(GeneratedCV).where(GeneratedCV.profile_id == profile.id)
                             .order_by(GeneratedCV.created_at.desc())).all())  # type: ignore[attr-defined]
