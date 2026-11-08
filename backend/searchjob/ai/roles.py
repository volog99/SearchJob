"""Ruoli AI: pacchetti in roles/<nome>/ (role.yaml, system.md, skills/*.md)."""

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from searchjob.ai.recommend import RoleRequirements

ROLES_DIR = Path(__file__).resolve().parents[3] / "roles"


class RoleSpec(BaseModel):
    name: str
    description: str = ""
    requirements: RoleRequirements
    output_schema: dict[str, Any]
    system_prompt: str
    skills: dict[str, str] = {}


def load_role(name: str, roles_dir: Path | None = None) -> RoleSpec:
    base = (roles_dir or ROLES_DIR) / name
    meta = yaml.safe_load((base / "role.yaml").read_text(encoding="utf-8"))
    skills_dir = base / "skills"
    skills = {p.stem: p.read_text(encoding="utf-8") for p in sorted(skills_dir.glob("*.md"))} if skills_dir.exists() else {}
    return RoleSpec(name=meta["name"], description=meta.get("description", ""),
                    requirements=RoleRequirements(**meta["requirements"]), output_schema=meta["output_schema"],
                    system_prompt=(base / "system.md").read_text(encoding="utf-8"), skills=skills)


def list_roles(roles_dir: Path | None = None) -> list[str]:
    base = roles_dir or ROLES_DIR
    return sorted(p.name for p in base.iterdir() if (p / "role.yaml").exists() and not p.name.startswith("_"))
