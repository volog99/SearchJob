import importlib.util
import shutil
import subprocess
from pathlib import Path

from sqlmodel import Session, select

from searchjob.ai.models import ProviderConnection

REPO = Path(__file__).resolve().parents[4]  # radice del progetto (backend/searchjob/assistant/devmode → ../../../..)


def sdk_installed() -> bool:
    return importlib.util.find_spec("claude_agent_sdk") is not None


def is_git_checkout(repo: Path) -> bool:
    try:
        out = subprocess.run(["git", "-C", str(repo), "rev-parse", "--show-toplevel"], capture_output=True,
                             text=True, encoding="utf-8", errors="replace", timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return out.returncode == 0 and Path(out.stdout.strip()).resolve() == repo.resolve()


def availability(session: Session, repo: Path | None = None) -> tuple[bool, str | None]:
    """(disponibile, motivo). Con Docker l'immagine non ha .git: la modalità resta spenta con il motivo."""
    if not is_git_checkout(repo or REPO):
        return False, "Serve una copia git del progetto (avvio da sorgente, non da Docker)"
    if shutil.which("bwrap") is None:
        return False, "Serve bubblewrap, il sandbox del sistema (Linux): installa il pacchetto «bubblewrap»"
    if not sdk_installed():
        return False, "Manca l'agente di sviluppo: installa con «uv sync --extra dev-agent»"
    if session.exec(select(ProviderConnection).where(ProviderConnection.provider == "anthropic")).first() is None:
        return False, "Serve un collegamento Anthropic (chiave API) in Impostazioni → Provider AI"
    return True, None
