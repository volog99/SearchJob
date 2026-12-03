"""API della manutenzione (solo amministratore): stato, controllo, pulizia con conferma, ripristino."""

import logging
import sqlite3
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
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
log = logging.getLogger(__name__)
FAILURES = (sqlite3.Error, OSError, SQLAlchemyError)  # il testo grezzo va nel log, all'interfaccia un messaggio fisso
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
    except MaintenanceBusy as exc:  # anche «È in corso una ricerca»
        raise HTTPException(409, str(exc)) from None
    except FAILURES:
        log.exception("Manutenzione non riuscita")
        raise HTTPException(500, "Manutenzione non riuscita: i dettagli sono nel log") from None
    return service.status(loc)


@router.get("/cleanup")
def cleanup_preview(session: SessionDep, _user: AdminUser,
                    months: Annotated[int | None, Query(ge=1, le=120)] = None) -> CleanupReport:
    return preview_cleanup(session, service.locations(), _months(session, months), datetime.now(UTC))


@router.post("/cleanup")
def cleanup_apply(body: CleanupIn, session: SessionDep, _user: AdminUser) -> CleanupReport:
    try:
        return apply_cleanup(session, service.locations(), _months(session, body.months), datetime.now(UTC))
    except MaintenanceBusy as exc:
        raise HTTPException(409, str(exc)) from None
    except FAILURES + (service.BackupFailed,):
        log.exception("Pulizia non riuscita")
        raise HTTPException(500, "Pulizia non riuscita: i dettagli sono nel log") from None
    except RuntimeError as exc:  # nessun database da salvare prima: messaggio nostro
        raise HTTPException(409, str(exc)) from None


@router.post("/restore")
def restore_good_backup(_user: AdminUser) -> RestoreOut:
    try:
        folder = restore_last_good(service.locations())
    except NoGoodBackup as exc:
        raise HTTPException(409, str(exc)) from None
    except FAILURES + (service.BackupFailed,):
        log.exception("Ripristino non riuscito")
        raise HTTPException(500, "Ripristino non riuscito: i dettagli sono nel log") from None
    return RestoreOut(backup=folder.name)
