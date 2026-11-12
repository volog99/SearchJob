import math

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from searchjob.api.deps import AdminUser, CurrentUser, SessionDep
from searchjob.core import keyguard, throttle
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
def setup(body: PasswordIn, admin: AdminUser) -> VaultStatus:
    """La cassaforte è unica per tutta l'installazione: la crea solo l'amministratore."""
    if vault.is_initialized():
        raise HTTPException(409, "La cassaforte è già stata creata")
    vault.setup(body.password)
    keyguard.remember(vault)  # da qui in poi si apre da sola (spec 2026-11-12)
    return status(admin)


@router.post("/unlock", response_model=VaultStatus)
def unlock(body: PasswordIn, session: SessionDep, user: CurrentUser) -> VaultStatus:
    key = str(user.id)
    if (wait := throttle.unlock_attempts.wait(key)) > 0:  # prima del calcolo costoso della chiave
        raise HTTPException(429, f"Troppi tentativi sbagliati. Riprova tra {math.ceil(wait)} secondi")
    if not vault.unlock(body.password):
        throttle.unlock_attempts.fail(key)
        raise HTTPException(400, "Password errata")
    throttle.unlock_attempts.ok(key)
    keyguard.remember(vault)  # ultima volta con la master password: poi la cassaforte si apre da sola
    ingest.resume_after_unlock(session)  # i documenti rimasti in attesa della cassaforte ripartono
    return status(user)


@router.post("/lock", response_model=VaultStatus)
def lock(admin: AdminUser) -> VaultStatus:
    """Chiuderla ferma invii, documenti e AI di tutti: solo l'amministratore."""
    vault.lock()
    return status(admin)
