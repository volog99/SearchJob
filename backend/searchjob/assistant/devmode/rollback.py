"""Ritorno automatico al punto di ripristino: prima di riavviare dopo «Applica»/«Annulla» si annota dove
tornare; se l'app riparte, il lifespan cancella la nota; se non parte, scripts/avvio.sh chiama questo modulo.
Uso: python -m searchjob.assistant.devmode.rollback   (codice 0 = versione precedente ripristinata)"""

import json
import sys
from pathlib import Path

from searchjob.assistant.devmode import worktree

PENDING = "devmode-ripristino.json"


def data_dir() -> Path:
    from searchjob.core.files import FILES_DIR

    return FILES_DIR.parent


def mark_pending(data: Path, target: str) -> None:
    data.mkdir(parents=True, exist_ok=True)
    (data / PENDING).write_text(json.dumps({"target": target}), encoding="utf-8")


def clear_pending(data: Path) -> None:
    (data / PENDING).unlink(missing_ok=True)


def rollback_if_pending(repo: Path, data: Path) -> str | None:
    """Se la nota c'è, l'ultima versione non è partita: si torna al punto annotato (solo su «personalizzazioni»)."""
    note = data / PENDING
    if not note.exists():
        return None
    try:
        target = str(json.loads(note.read_text(encoding="utf-8"))["target"])
    except (ValueError, KeyError):
        target = ""
    clear_pending(data)
    branch = worktree._git(repo, "rev-parse", "--abbrev-ref", "HEAD", check=False).stdout.strip()
    if not target or branch != worktree.BRANCH:
        return None
    if worktree._git(repo, "reset", "-q", "--hard", target, check=False).returncode != 0:
        return None
    return f"Ripristinata la versione precedente ({target})"


if __name__ == "__main__":
    from searchjob.assistant.devmode.available import REPO

    message = rollback_if_pending(REPO, data_dir())
    sys.stdout.write((message or "Nessun ripristino da fare") + "\n")
    sys.exit(0 if message else 1)
