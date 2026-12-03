"""Sinonimi dei mestieri e competenze dalla classificazione europea ESCO in italiano (facoltativa).
Senza i file in `data/esco/` ogni funzione restituisce un ripiego vuoto e nulla si rompe."""

import csv
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ESCO_DIR = Path(__file__).resolve().parents[3] / "data" / "esco"
MAX_SYNONYMS = 8


def _key(text: str) -> str:
    folded = unicodedata.normalize("NFD", text.lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(c for c in folded if not unicodedata.combining(c))).split())


@dataclass
class EscoIndex:
    occupations: dict[str, list[str]] = field(default_factory=dict)  # etichetta → [principale, sinonimi…]
    skills: dict[str, str] = field(default_factory=dict)  # etichetta o sinonimo → etichetta principale
    codes: dict[str, tuple[str, str]] = field(default_factory=dict)  # etichetta → (URI ESCO, etichetta principale)
    entries: list[Occupation] = field(default_factory=list)  # un mestiere per riga, nell'ordine del file


@dataclass(frozen=True)
class Occupation:
    uri: str
    labels: tuple[str, ...]  # principale, poi i sinonimi
    isco: str  # codice ISCO-08 (vuoto se manca)


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@lru_cache
def load_index() -> EscoIndex | None:
    occupations, skills = ESCO_DIR / "occupations_it.csv", ESCO_DIR / "skills_it.csv"
    if not occupations.exists():
        return None
    index = EscoIndex()
    for row in _rows(occupations):
        labels = [row["preferredLabel"].strip(), *(a.strip() for a in (row.get("altLabels") or "").splitlines())]
        labels = list(dict.fromkeys(label for label in labels if label))
        if labels:
            isco = (row.get("iscoGroup") or "").strip()
            index.entries.append(Occupation(row.get("conceptUri") or "", tuple(labels), isco))
        for label in labels:
            index.occupations.setdefault(_key(label), labels)
            if labels:
                index.codes.setdefault(_key(label), (row.get("conceptUri") or "", labels[0]))
    if skills.exists():
        for row in _rows(skills):
            preferred = row["preferredLabel"].strip()
            for label in [preferred, *(row.get("altLabels") or "").splitlines()]:
                if label.strip():
                    index.skills.setdefault(_key(label), preferred)
    return index


def occupations() -> list[Occupation]:
    """Tutti i mestieri ESCO (lista vuota senza i file)."""
    index = load_index()
    return list(index.entries) if index else []


def synonyms(role: str) -> list[str]:
    """Altri nomi dello stesso mestiere (al massimo 8), senza il ruolo cercato."""
    index = load_index()
    labels = index.occupations.get(_key(role or "")) if index else None
    if not labels:
        return []
    return [label for label in labels if _key(label) != _key(role)][:MAX_SYNONYMS]


def occupation_uri(role: str) -> str | None:
    """URI ESCO del mestiere (dall'etichetta o da un sinonimo), per le fonti che filtrano per codice (EURES)."""
    index = load_index()
    found = index.codes.get(_key(role or "")) if index else None
    return found[0] or None if found else None


def skill_group(skill: str) -> str | None:
    """Etichetta ESCO principale di una competenza (anche se scritta con un sinonimo)."""
    index = load_index()
    return index.skills.get(_key(skill or "")) if index else None
