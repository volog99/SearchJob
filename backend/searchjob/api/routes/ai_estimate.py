"""Stima del costo di un pulsante AI (lavori rimandati R2)."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from searchjob.ai.estimate import Estimate, estimate
from searchjob.api.deps import CurrentUser, SessionDep

router = APIRouter(prefix="/ai", tags=["ai"])
ROLE_NAME = r"^[a-z][a-z_]{1,40}$"  # solo nomi di cartella dei ruoli, niente percorsi


@router.get("/estimate", response_model=Estimate)
def read_estimate(role: Annotated[str, Query(pattern=ROLE_NAME)], session: SessionDep, user: CurrentUser,
                  calls: Annotated[int, Query(ge=1, le=20)] = 1) -> Estimate:
    try:
        return estimate(session, role, user.id, calls)
    except FileNotFoundError:
        raise HTTPException(404, "Ruolo AI sconosciuto") from None
