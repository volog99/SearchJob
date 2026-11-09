import uuid
from typing import Any
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlmodel import Session

from searchjob.connectors import mcp_client
from searchjob.connectors.models import Connector
from searchjob.core.vault import VaultLocked, vault
from searchjob.jobs.webpolicy import private


def is_local(url: str) -> bool:
    return urlsplit(url).hostname in ("localhost", "127.0.0.1")


def check_url(url: str) -> None:
    """HTTPS pubblico, oppure un server sulla stessa macchina (localhost); mai altri indirizzi della rete di casa."""
    parts = urlsplit(url)
    if parts.hostname in ("localhost", "127.0.0.1") and parts.scheme in ("http", "https"):
        return
    if parts.scheme != "https" or private(url):
        raise ValueError("Serve un indirizzo https pubblico oppure http://localhost")


def owned(session: Session, user: Any, connector_id: uuid.UUID) -> Connector:
    conn = session.get(Connector, connector_id)
    if conn is None or conn.owner_id != user.id:
        raise HTTPException(404, "Connettore non trovato")
    return conn


def token(conn: Connector) -> str | None:
    try:
        return vault.get_secret(f"connector:{conn.id}")
    except VaultLocked:
        raise HTTPException(423, "Sblocca la cassaforte per usare i connettori") from None


def verify(session: Session, conn: Connector) -> Connector:
    try:
        conn.tools, conn.status, conn.last_error = mcp_client.list_tools(conn, token(conn)), "ok", None
    except mcp_client.ConnectorError as exc:
        conn.status, conn.last_error = "errore", str(exc)[:500]
    session.add(conn)
    session.commit()
    session.refresh(conn)
    return conn


def call(conn: Connector, name: str, args: dict[str, Any]) -> mcp_client.ToolResult:
    if not conn.enabled:
        raise HTTPException(409, "Connettore disattivato")
    try:
        return mcp_client.call_tool(conn, token(conn), name, args)
    except mcp_client.ConnectorError as exc:
        raise HTTPException(502, str(exc)) from None
