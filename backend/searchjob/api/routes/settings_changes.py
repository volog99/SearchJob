import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ValidationError

from searchjob.api.deps import AdminUser, CurrentUser, SessionDep
from searchjob.api.routes.app_settings import AppSettingsIn
from searchjob.jobs.levels import catalog
from searchjob.settings import changes

router = APIRouter(prefix="/settings", tags=["settings_changes"])


class ImportIn(BaseModel):
    values: dict[str, Any]
    apply: bool = False


@router.get("/changes")
def list_changes(session: SessionDep, _: CurrentUser, section: str | None = None) -> list[dict[str, Any]]:
    return changes.list_changes(session, section)


@router.post("/changes/{change_id}/undo")
def undo_change(change_id: uuid.UUID, session: SessionDep, _: AdminUser) -> dict[str, bool]:
    reason = changes.undo(session, change_id)
    if reason:
        raise HTTPException(status_code=409, detail=reason)
    return {"ok": True}


@router.get("/levels")
def levels_catalog(_: CurrentUser) -> list[dict[str, Any]]:
    return catalog()


@router.get("/export")
def export_settings(session: SessionDep, _: CurrentUser) -> dict[str, Any]:
    return changes.export_values(session)


@router.post("/import")
def import_settings(body: ImportIn, session: SessionDep, user: AdminUser) -> dict[str, Any]:
    return changes.import_values(session, body.values, body.apply, user.full_name or "", _check_value)


def _check_value(key: str, value: Any) -> tuple[str | None, Any]:
    try:
        return None, getattr(AppSettingsIn.model_validate({key: value}), key)
    except ValidationError:
        return "valore non valido", None
