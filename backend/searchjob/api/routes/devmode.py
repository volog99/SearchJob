from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from searchjob.api.deps import AdminUser, SessionDep
from searchjob.assistant.devmode import available
from searchjob.settings.service import get_settings, update_settings

router = APIRouter(tags=["devmode"])


class DevModeOut(BaseModel):
    enabled: bool
    available: bool
    reason: str | None


class DevModeIn(BaseModel):
    enabled: bool


def _state(session: SessionDep) -> DevModeOut:
    ok, reason = available.availability(session)
    return DevModeOut(enabled=get_settings(session).dev_mode, available=ok, reason=reason)


@router.get("/settings/dev-mode", response_model=DevModeOut)
def read_dev_mode(session: SessionDep, _admin: AdminUser) -> DevModeOut:
    return _state(session)


@router.put("/settings/dev-mode", response_model=DevModeOut)
def set_dev_mode(body: DevModeIn, session: SessionDep, _admin: AdminUser) -> DevModeOut:
    if body.enabled:
        ok, reason = available.availability(session)
        if not ok:
            raise HTTPException(409, reason or "Modalità sviluppatore non disponibile")
    update_settings(session, {"dev_mode": body.enabled})
    return _state(session)
