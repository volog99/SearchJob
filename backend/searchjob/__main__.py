"""Riga di comando: `python -m searchjob mcp` avvia il server MCP su stdio (per Claude Desktop e simili)."""

import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]  # `.env` e database sono indicati rispetto a backend/

USAGE = "Uso: python -m searchjob mcp"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args != ["mcp"]:
        sys.stderr.write(USAGE + "\n")  # stdout è riservato al protocollo MCP
        return 2
    os.chdir(BACKEND)
    from searchjob.api.mcp_server.server import run

    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
