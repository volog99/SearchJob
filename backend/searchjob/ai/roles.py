"""Ruoli AI: pacchetti in roles/<nome>/ (role.yaml, system.md, skills/*.md)."""

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from searchjob.ai.recommend import RoleRequirements

ROLES_DIR = Path(__file__).resolve().parents[3] / "roles"
DEFAULT_MAX_TOKENS = 4096
OTHER_GROUP = "Altri"
DEFAULT_ORDER = 999


class RoleSpec(BaseModel):
    name: str
    label: str = ""  # nome mostrato all'utente (spec Selezione rapida §7.1); l'id resta nelle «Avanzate»
    group: str = OTHER_GROUP
    order: int = DEFAULT_ORDER
    description: str = ""
    requirements: RoleRequirements
    output_schema: dict[str, Any] = {}
    system_prompt: str = ""
    skills: dict[str, str] = {}
    max_tokens: int = DEFAULT_MAX_TOKENS  # limite della risposta; i ruoli con JSON lungo lo alzano


def _readable(name: str) -> str:
    return name.replace("_", " ").strip().capitalize() or name


def load_role(name: str, roles_dir: Path | None = None) -> RoleSpec:
    base = (roles_dir or ROLES_DIR) / name
    meta = yaml.safe_load((base / "role.yaml").read_text(encoding="utf-8"))
    skills_dir = base / "skills"
    skills = {p.stem: p.read_text(encoding="utf-8") for p in sorted(skills_dir.glob("*.md"))} if skills_dir.exists() else {}
    system = base / "system.md"
    return RoleSpec(name=meta["name"], label=meta.get("label") or _readable(meta["name"]),
                    group=meta.get("group") or OTHER_GROUP, order=int(meta.get("order") or DEFAULT_ORDER),
                    description=meta.get("description", ""),
                    requirements=RoleRequirements(**meta["requirements"]), output_schema=meta.get("output_schema") or {},
                    system_prompt=system.read_text(encoding="utf-8") if system.exists() else "", skills=skills,
                    max_tokens=int(meta.get("max_tokens") or DEFAULT_MAX_TOKENS))


def list_roles(roles_dir: Path | None = None) -> list[str]:
    base = roles_dir or ROLES_DIR
    return sorted(p.name for p in base.iterdir() if (p / "role.yaml").exists() and not p.name.startswith("_"))


def ordered_roles(roles_dir: Path | None = None) -> list[RoleSpec]:
    """Tutti i ruoli per area: le aree nell'ordine del loro primo ruolo, poi `order` e nome."""
    specs = [load_role(n, roles_dir) for n in list_roles(roles_dir)]
    first: dict[str, int] = {}
    for s in specs:
        first[s.group] = min(first.get(s.group, s.order), s.order)
    return sorted(specs, key=lambda s: (first[s.group], s.group, s.order, s.name))
