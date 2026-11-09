from typing import Any

from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.plugins import install
from searchjob.plugins.models import Plugin
from searchjob.profiles.models import Profile


class CommandError(Exception):
    pass


def run_command(session: Session, profile: Profile, plugin: Plugin, command_id: str, inputs: dict[str, Any]) -> dict:
    """Esegue un comando del plugin con il suo ruolo: passa da run_role (pseudonimizzazione, budget, schema)."""
    if not plugin.enabled:
        raise CommandError("Plugin disattivato")
    command = next((c for c in plugin.commands if c.get("id") == command_id), None)
    if command is None:
        raise LookupError("Comando non trovato")
    fields = {f.get("nome") for f in command.get("campi") or []}
    payload = {k: str(v)[:8000] for k, v in inputs.items() if k in fields}
    return run_role(command["ruolo"], payload, profile_id=profile.id, session=session,
                    roles_dir=install.PLUGINS_DIR / plugin.name / "roles")
