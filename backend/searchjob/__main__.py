"""Riga di comando: `python -m searchjob mcp` avvia il server MCP su stdio (per Claude Desktop e simili);
`python -m searchjob ritorno-chiavi` riporta le chiavi al formato della versione precedente."""

import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]  # `.env` e database sono indicati rispetto a backend/

USAGE = "Uso: python -m searchjob mcp | ritorno-chiavi"


def ritorno_chiavi() -> int:
    from searchjob.core import keyguard
    from searchjob.core import vault as vault_module

    box = vault_module.vault
    if not box.is_unlocked and not (keyguard.load_key() and box.unlock_with_key(keyguard.load_key())):
        sys.stderr.write("La cassaforte è chiusa: aprila dall'app e riprova.\n")
        return 1
    moved = box.downgrade_keys_tier()
    sys.stdout.write(f"{moved} chiave riportata al formato precedente.\n" if moved == 1
                     else f"{moved} chiavi riportate al formato precedente.\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    os.chdir(BACKEND)
    if args == ["ritorno-chiavi"]:
        return ritorno_chiavi()
    if args != ["mcp"]:
        sys.stderr.write(USAGE + "\n")  # stdout è riservato al protocollo MCP
        return 2
    from searchjob.api.mcp_server.server import run

    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
