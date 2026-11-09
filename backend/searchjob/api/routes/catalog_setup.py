"""«Aggiungi connettore» dalla libreria: Verifica (non salva) e Salva (spec Selezione rapida §5.3)."""

import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.catalog import connector_setup
from searchjob.catalog.connector_setup import ConnectorSetupCheck, ConnectorSetupSaved

router = APIRouter(prefix="/catalog/connettori", tags=["catalog"])


class ConnectorSetupIn(BaseModel):
    values: dict[str, str] = Field(default_factory=dict)
    profile_id: uuid.UUID | None = None
    accept_terms: bool = False


@router.post("/{item_id}/verify", response_model=ConnectorSetupCheck)
def verify_connector(item_id: str, body: ConnectorSetupIn, session: SessionDep,
                     user: CurrentUser) -> ConnectorSetupCheck:
    try:
        return connector_setup.verify(session, user, item_id, body.values)
    except connector_setup.SetupError as exc:
        raise HTTPException(exc.status, exc.message) from None


@router.post("/{item_id}/save", response_model=ConnectorSetupSaved)
def save_connector(item_id: str, body: ConnectorSetupIn, session: SessionDep,
                   user: CurrentUser) -> ConnectorSetupSaved:
    try:
        return connector_setup.save(session, user, item_id, body.values, profile_id=body.profile_id,
                                    accept_terms=body.accept_terms)
    except connector_setup.SetupError as exc:
        raise HTTPException(exc.status, exc.message) from None
