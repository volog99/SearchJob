"""Sinonimi dei mestieri e competenze dalla classificazione europea ESCO in italiano (facoltativa).
Senza i file in `data/esco/` ogni funzione restituisce un ripiego vuoto e nulla si rompe."""

import csv
import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

ESCO_DIR = Path(__file__).resolve().parents[3] / "data" / "esco"
MAX_SYNONYMS = 8
RELATIONS = "occupationSkillRelations_it.csv"  # competenze essenziali e facoltative di ogni mestiere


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


@dataclass
class EscoRelations:
    """Competenze dei mestieri (`occupationSkillRelations_it.csv`), per i ruoli vicini."""
    essential: dict[str, frozenset[str]]  # URI del mestiere → URI delle competenze essenziali
    optional: dict[str, frozenset[str]]  # … e facoltative
    by_skill: dict[str, frozenset[str]]  # URI della competenza → mestieri che la chiedono come essenziale
    skill_labels: dict[str, str]  # URI della competenza → etichetta principale
    skill_uris: dict[str, str]  # etichetta o sinonimo (chiave) → URI della competenza


@lru_cache
def load_relations() -> EscoRelations | None:
    """`None` se manca il file delle relazioni (installazione ESCO precedente a T14) o quello delle competenze."""
    relations, skills = ESCO_DIR / RELATIONS, ESCO_DIR / "skills_it.csv"
    if not relations.exists() or not skills.exists():
        return None
    labels: dict[str, str] = {}
    uris: dict[str, str] = {}
    for row in _rows(skills):
        uri, preferred = (row.get("conceptUri") or "").strip(), (row.get("preferredLabel") or "").strip()
        if uri and preferred:
            labels[uri] = preferred
            for label in [preferred, *(row.get("altLabels") or "").splitlines()]:
                if label.strip():
                    uris.setdefault(_key(label), uri)
    kinds: dict[str, dict[str, set[str]]] = {"essential": {}, "optional": {}}
    by_skill: dict[str, set[str]] = {}
    for row in _rows(relations):
        occ, skill, kind = row.get("occupationUri") or "", row.get("skillUri") or "", row.get("relationType") or ""
        if occ and skill in labels and kind in kinds:
            kinds[kind].setdefault(occ, set()).add(skill)
            if kind == "essential":
                by_skill.setdefault(skill, set()).add(occ)
    return EscoRelations(_freeze(kinds["essential"]), _freeze(kinds["optional"]), _freeze(by_skill), labels, uris)


def _freeze(groups: dict[str, set[str]]) -> dict[str, frozenset[str]]:
    return {k: frozenset(v) for k, v in groups.items()}


def skills_fingerprint() -> str | None:
    """Impronta del file delle competenze (`None` se non c'è): cambia il file, cambiano i vettori salvati."""
    path = ESCO_DIR / "skills_it.csv"
    if not path.exists():
        return None
    stat = path.stat()
    return _digest(path, stat.st_size, stat.st_mtime_ns)


@lru_cache(maxsize=4)
def _digest(path: Path, _size: int, _mtime: int) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def skill_labels() -> list[tuple[str, str, str]]:
    """(URI, etichetta principale, etichetta o sinonimo) di tutte le competenze; vuoto senza il file."""
    path = ESCO_DIR / "skills_it.csv"
    out: list[tuple[str, str, str]] = []
    for row in _rows(path) if path.exists() else []:
        uri, preferred = (row.get("conceptUri") or "").strip(), (row.get("preferredLabel") or "").strip()
        if uri and preferred:
            labels = [preferred, *(a.strip() for a in (row.get("altLabels") or "").splitlines())]
            out += [(uri, preferred, label) for label in dict.fromkeys(labels) if label]
    return out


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
