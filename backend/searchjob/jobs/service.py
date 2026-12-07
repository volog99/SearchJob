"""Interfaccia degli annunci per gli altri moduli: file ESCO delle competenze, testo ripulito e mansioni del profilo."""

from pathlib import Path
from typing import Any

from searchjob.jobs import esco
from searchjob.jobs.clean import posting_for_ai
from searchjob.jobs.occupation import occupation
from searchjob.jobs.related_roles import candidate_roles

__all__ = ["esco_dir", "posting_for_ai", "profile_occupations", "skill_labels", "skills_fingerprint"]

skill_labels = esco.skill_labels
skills_fingerprint = esco.skills_fingerprint


def esco_dir() -> Path:
    """Cartella dei file ESCO sul PC (`data/esco/`)."""
    return esco.ESCO_DIR


def profile_occupations(profile: Any) -> set[str]:
    """URI ESCO delle mansioni del profilo (cercate, titolo, esperienze); vuoto se nessuna è riconosciuta."""
    return {uri for name in candidate_roles(profile) if (uri := occupation(name)[0])}
