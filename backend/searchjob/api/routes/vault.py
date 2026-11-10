from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core.vault import vault
from searchjob.documents import ingest

router = APIRouter(prefix="/vault", tags=["vault"])


class PasswordIn(BaseModel):
    password: str = Field(min_length=8)


class VaultStatus(BaseModel):
    initialized: bool
    unlocked: bool


@router.get("/status", response_model=VaultStatus)
def status(_: CurrentUser) -> VaultStatus:
    return VaultStatus(initialized=vault.is_initialized(), unlocked=vault.is_unlocked)


@router.post("/setup", response_model=VaultStatus)
def setup(body: PasswordIn, _: CurrentUser) -> VaultStatus:
    if vault.is_initialized():
        raise HTTPException(409, "La cassaforte è già stata creata")
    vault.setup(body.password)
    return status(_)


@router.post("/unlock", response_model=VaultStatus)
def unlock(body: PasswordIn, session: SessionDep, _: CurrentUser) -> VaultStatus:
    if not vault.unlock(body.password):
        raise HTTPException(400, "Password errata")
    ingest.resume_after_unlock(session)  # i documenti rimasti in attesa della cassaforte ripartono
    return status(_)


@router.post("/lock", response_model=VaultStatus)
def lock(_: CurrentUser) -> VaultStatus:
    vault.lock()
    return status(_)
