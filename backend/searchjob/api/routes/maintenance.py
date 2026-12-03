"""API della manutenzione (solo amministratore): stato, controllo, pulizia con conferma, ripristino."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlmodel import Session

from searchjob.api.deps import AdminUser, SessionDep
from searchjob.maintenance import (
    DEFAULT_MONTHS,
    CleanupReport,
    MaintenanceBusy,
    MaintenanceStatus,
    NoGoodBackup,
    apply_cleanup,
    check_and_compact,
    preview_cleanup,
    restore_last_good,
    schedule,  # noqa: F401  registra l'attività mensile nel worker
    service,
)
from searchjob.settings.service import get_settings

router = APIRouter(prefix="/maintenance", tags=["maintenance"])
Months = Annotated[int, Field(ge=1, le=120)]


class CleanupIn(BaseModel):
    months: Months | None = None
    confirm: Literal[True]  # la cancellazione parte solo con la conferma esplicita dell'interfaccia


class RestoreOut(BaseModel):
    backup: str


def _months(session: Session, months: int | None) -> int:
    return months or get_settings(session).cleanup_months or DEFAULT_MONTHS


@router.get("")
def maintenance_status(_user: AdminUser) -> MaintenanceStatus:
    return service.status(service.locations())


@router.post("/run")
def run_maintenance(_user: AdminUser) -> MaintenanceStatus:
    loc = service.locations()
    try:
        check_and_compact(loc, datetime.now(UTC))
    except MaintenanceBusy as exc:
        raise HTTPException(409, str(exc)) from None
    return service.status(loc)


@router.get("/cleanup")
def cleanup_preview(session: SessionDep, _user: AdminUser,
                    months: Annotated[int | None, Query(ge=1, le=120)] = None) -> CleanupReport:
    return preview_cleanup(session, service.locations(), _months(session, months), datetime.now(UTC))


@router.post("/cleanup")
def cleanup_apply(body: CleanupIn, session: SessionDep, _user: AdminUser) -> CleanupReport:
    try:
        return apply_cleanup(session, service.locations(), _months(session, body.months), datetime.now(UTC))
    except RuntimeError as exc:  # già in corso, o nessun database da salvare prima
        raise HTTPException(409, str(exc)) from None


@router.post("/restore")
def restore_good_backup(_user: AdminUser) -> RestoreOut:
    try:
        folder = restore_last_good(service.locations())
    except NoGoodBackup as exc:
        raise HTTPException(409, str(exc)) from None
    return RestoreOut(backup=folder.name)
