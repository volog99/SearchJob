"""Client MCP sincrono (le rotte sono sincrone): elenco e chiamata degli strumenti, con timeout e risultati
tagliati. I risultati sono dati esterni: chi li passa a un AI li tratta come dati, mai come istruzioni."""

from dataclasses import dataclass
from typing import Any

import anyio
import httpx2
from mcp import Client, StdioServerParameters
from mcp.client.streamable_http import streamable_http_client

from searchjob.connectors.models import Connector

TIMEOUT = 30
MAX_RESULT = 8000
MAX_EVENT = 2_000_000  # un evento SSE più grande viene rifiutato dall'SDK invece di restare in memoria


class ConnectorError(Exception):
    pass


@dataclass
class ToolResult:
    text: str
    is_error: bool


def _server(conn: Connector, token: str | None) -> Any:
    if conn.transport == "stdio":
        command = conn.command or []
        if not command:
            raise ConnectorError("Comando del connettore mancante")
        return StdioServerParameters(command=command[0], args=command[1:])  # ambiente minimo: niente segreti
    from searchjob.connectors.service import check_url

    try:  # il nome può puntare altrove rispetto a quando il connettore è stato creato
        check_url(conn.url or "")
    except ValueError as exc:
        raise ConnectorError(str(exc)) from exc
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return streamable_http_client(conn.url or "", http_client=httpx2.AsyncClient(headers=headers, timeout=TIMEOUT),
                                  max_sse_event_size=MAX_EVENT)


def _collect(parts: Any) -> str:
    """Unisce le parti del risultato fermandosi appena supera MAX_RESULT (niente copie intere in memoria)."""
    out, size = [], 0
    for part in parts:
        out.append(part[:MAX_RESULT - size + 1])
        size += len(out[-1]) + 1
        if size > MAX_RESULT:
            return "\n".join(out)[:MAX_RESULT] + "\n[…risultato tagliato]"
    return "\n".join(out)


def _message(exc: BaseException) -> str:
    while isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        exc = exc.exceptions[0]
    return f"{type(exc).__name__}: {exc}"[:400]


def _run(conn: Connector, token: str | None, action: Any) -> Any:
    async def main() -> Any:
        with anyio.fail_after(TIMEOUT):
            async with Client(_server(conn, token), read_timeout_seconds=TIMEOUT) as client:
                return await action(client)
    try:
        return anyio.run(main)
    except TimeoutError:
        raise ConnectorError(f"Il connettore non ha risposto in tempo ({TIMEOUT} s)") from None
    except ConnectorError:
        raise
    except Exception as exc:  # noqa: BLE001 - server spento, comando inesistente, protocollo errato
        raise ConnectorError(f"Connettore non raggiungibile: {_message(exc)}") from None


def list_tools(conn: Connector, token: str | None) -> list[dict[str, Any]]:
    async def action(client: Client) -> list[dict[str, Any]]:
        result = await client.list_tools()
        return [{"name": t.name, "description": (t.description or "")[:500],
                 "input_schema": t.input_schema or {"type": "object"},
                 "read_only": bool(t.annotations and t.annotations.read_only_hint)} for t in result.tools]
    return _run(conn, token, action)


def call_tool(conn: Connector, token: str | None, name: str, args: dict[str, Any]) -> ToolResult:
    async def action(client: Client) -> ToolResult:
        result = await client.call_tool(name, args)
        parts = (getattr(c, "text", None) or f"[{getattr(c, 'type', 'contenuto')}]" for c in result.content)
        return ToolResult(_collect(parts), bool(result.is_error))
    return _run(conn, token, action)
