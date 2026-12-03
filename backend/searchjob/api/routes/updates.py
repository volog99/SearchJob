"""Aggiornamento con un clic (spec otto funzioni §2.7): stato dell'avviso, controllo, «Aggiorna»."""

from fastapi import APIRouter, HTTPException

from searchjob.api.deps import AdminUser, CurrentUser
from searchjob.updates import service
from searchjob.updates.service import UpdateStatus

router = APIRouter(prefix="/updates", tags=["updates"])


@router.get("/")
def read_update_status(_: CurrentUser) -> UpdateStatus:
    """Ultimo controllo in memoria: versione nuova, titoli dei commit, esito dell'ultimo aggiornamento."""
    return service.status()


@router.post("/check")
def check_updates(_: AdminUser) -> UpdateStatus:
    return service.refresh()


@router.post("/apply")
def apply_update(_: AdminUser) -> UpdateStatus:
    """Il server esce con il codice 4: `avvia.ps1` aggiorna e riavvia (o torna alla versione di prima)."""
    try:
        return service.request_update()
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.delete("/failure")
def dismiss_update_failure(_: AdminUser) -> UpdateStatus:
    service.dismiss_failure()
    return service.status()
