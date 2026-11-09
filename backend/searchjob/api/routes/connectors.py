import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, model_validator
from sqlmodel import col, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.connectors import service
from searchjob.connectors.models import Connector
from searchjob.core.vault import VaultLocked, vault

router = APIRouter(tags=["connectors"])


class ConnectorIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    transport: Literal["http", "stdio"]
    url: str | None = Field(default=None, max_length=500)
    command: list[str] | None = Field(default=None, max_length=30)
    token: str | None = Field(default=None, max_length=4000)
    enabled: bool = True  # una proposta di «Cerca con il sistema» nasce spenta

    @model_validator(mode="after")
    def _target(self) -> ConnectorIn:
        if self.transport == "http":
            if not self.url:
                raise ValueError("Indica l'indirizzo del connettore")
            service.check_url(self.url)
        elif not self.command:
            raise ValueError("Indica il comando del connettore locale")
        return self


class ConnectorOut(BaseModel):
    id: uuid.UUID
    name: str
    transport: str
    url: str | None
    command: list[str] | None
    enabled: bool
    tools: list[dict[str, Any]]
    trusted_tools: list[str] = []
    status: str
    last_error: str | None
    has_token: bool = False
    created_at: datetime


class EnabledIn(BaseModel):
    enabled: bool


class CallIn(BaseModel):
    args: dict[str, Any] = {}


def _out(conn: Connector) -> ConnectorOut:
    try:
        has_token = vault.has_secret(f"connector:{conn.id}")
    except VaultLocked:
        has_token = False
    return ConnectorOut(**{**conn.model_dump(), "trusted_tools": conn.trusted_tools or []}, has_token=has_token)


@router.get("/connectors", response_model=list[ConnectorOut])
def list_connectors(session: SessionDep, user: CurrentUser) -> list[ConnectorOut]:
    rows = session.exec(select(Connector).where(Connector.owner_id == user.id).order_by(col(Connector.created_at)))
    return [_out(c) for c in rows.all()]


@router.post("/connectors", response_model=ConnectorOut)
def create_connector(body: ConnectorIn, session: SessionDep, user: CurrentUser) -> ConnectorOut:
    if body.transport == "stdio" and not user.is_superuser:
        raise HTTPException(403, "Solo l'amministratore può collegare un connettore locale (comando)")
    if body.url and service.is_local(body.url) and not user.is_superuser:
        raise HTTPException(403, "Solo l'amministratore può collegare un servizio su questa macchina (localhost)")
    conn = Connector(owner_id=user.id, name=body.name, transport=body.transport, url=body.url, command=body.command,
                     enabled=body.enabled)
    if body.token:
        try:
            vault.put_secret(f"connector:{conn.id}", body.token)
        except VaultLocked:
            raise HTTPException(423, "Sblocca la cassaforte per salvare il token") from None
    session.add(conn)
    session.commit()
    session.refresh(conn)
    return _out(conn)


@router.post("/connectors/{connector_id}/verify", response_model=ConnectorOut)
def verify_connector(connector_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> ConnectorOut:
    return _out(service.verify(session, service.owned(session, user, connector_id)))


@router.put("/connectors/{connector_id}", response_model=ConnectorOut)
def set_enabled(connector_id: uuid.UUID, body: EnabledIn, session: SessionDep, user: CurrentUser) -> ConnectorOut:
    conn = service.owned(session, user, connector_id)
    conn.enabled = body.enabled
    session.add(conn)
    session.commit()
    session.refresh(conn)
    return _out(conn)


class TrustIn(BaseModel):
    trusted: bool


@router.put("/connectors/{connector_id}/tools/{tool}/trust", response_model=ConnectorOut)
def trust_tool(connector_id: uuid.UUID, tool: str, body: TrustIn, session: SessionDep, user: CurrentUser) -> ConnectorOut:
    """L'utente decide quali strumenti di sola lettura l'assistente usa senza chiedere: la dichiarazione del
    server MCP da sola non basta (può mentire)."""
    conn = service.owned(session, user, connector_id)
    info = next((t for t in conn.tools or [] if t.get("name") == tool), None)
    if info is None:
        raise HTTPException(404, "Strumento non trovato")
    if body.trusted and not info.get("read_only"):
        raise HTTPException(409, "Uno strumento con effetti chiede sempre conferma")
    trusted = [t for t in conn.trusted_tools or [] if t != tool] + ([tool] if body.trusted else [])
    conn.trusted_tools = trusted
    session.add(conn)
    session.commit()
    session.refresh(conn)
    return _out(conn)


@router.delete("/connectors/{connector_id}", status_code=204)
def delete_connector(connector_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Response:
    conn = service.owned(session, user, connector_id)
    try:
        vault.delete_secret(f"connector:{conn.id}")
    except VaultLocked:
        raise HTTPException(423, "Sblocca la cassaforte per rimuovere il connettore") from None
    session.delete(conn)
    session.commit()
    return Response(status_code=204)


@router.post("/connectors/{connector_id}/tools/{tool}/call")
def call_tool(connector_id: uuid.UUID, tool: str, body: CallIn, session: SessionDep,
              user: CurrentUser) -> dict[str, Any]:
    result = service.call(service.owned(session, user, connector_id), tool, body.args)
    return {"text": result.text, "is_error": result.is_error}
