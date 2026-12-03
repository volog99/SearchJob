"""Voce pronta per `claude_desktop_config.json` (Impostazioni → Connettori → «Copia»), spec connettori C §2.3."""

import sys
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from searchjob.api.deps import CurrentUser

router = APIRouter(tags=["mcp"])


class McpConfigOut(BaseModel):
    config: dict[str, Any]  # da incollare dentro `claude_desktop_config.json`
    command: str  # la stessa cosa, da riga di comando


def entry(python: str) -> dict[str, Any]:
    return {"mcpServers": {"searchjob": {"command": python, "args": ["-m", "searchjob", "mcp"]}}}


@router.get("/mcp/config", response_model=McpConfigOut)
def mcp_config(_: CurrentUser) -> McpConfigOut:
    """Il Python di SearchJob: il pacchetto è installato lì, il server parte da qualunque cartella."""
    return McpConfigOut(config=entry(sys.executable), command=f'"{sys.executable}" -m searchjob mcp')
