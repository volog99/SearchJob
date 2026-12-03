"""Distanze tra comuni italiani calcolate in locale (data-static/comuni.json), senza servizi esterni."""

import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA = Path(__file__).resolve().parents[3] / "data-static" / "comuni.json"


def _key(name: str) -> str:
    name = re.sub(r"\(\s*[A-Za-z]{2}\s*\)", "", name)
    s = unicodedata.normalize("NFD", name.lower())
    return "".join(c for c in s if c.isalnum())


@lru_cache
def comuni() -> tuple[dict[str, Any], ...]:
    """Tutti i comuni italiani: n (nome), p (sigla provincia), cc, cap, lat, lon."""
    return tuple(json.loads(DATA.read_text(encoding="utf-8")))


@lru_cache
def _index() -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for c in comuni():
        index.setdefault(_key(c["n"]), c)
    return index


def find_comune(name: str | None) -> dict[str, Any] | None:
    if not name:
        return None
    first = re.split(r"[,;/]", name)[0]
    return _index().get(_key(first))


def distance_km(comune_a: str | None, comune_b: str | None) -> float | None:
    a, b = find_comune(comune_a), find_comune(comune_b)
    return km_between(a, b) if a and b else None


def km_between(a: dict[str, Any], b: dict[str, Any]) -> float:
    """Distanza in linea d'aria tra due comuni già trovati (`find_comune`/`resolve_comune`)."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


@lru_cache
def _homonyms() -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for c in comuni():
        groups.setdefault(_key(c["n"]), []).append(c)
    return groups


def resolve_comune(name: str | None) -> dict[str, Any] | None:
    """Come `find_comune`, ma senza indovinare: con due comuni omonimi (Castro BG e LE) serve la sigla «(BG)»."""
    if not name:
        return None
    first = re.split(r"[,;/]", name)[0]
    found = _homonyms().get(_key(first), [])
    prov = re.search(r"\(\s*([A-Za-z]{2})\s*\)", first)
    if prov:
        found = [c for c in found if c["p"] == prov.group(1).upper()]
    return found[0] if len(found) == 1 else None


_REGION_NAMES = {"emilia_romagna": "Emilia-Romagna", "friuli_vg": "Friuli-Venezia Giulia", "valle_aosta": "Valle d'Aosta",
                 "bolzano": "Provincia di Bolzano", "trento": "Provincia di Trento"}


def region_of(comune: str | None) -> str | None:
    """Regione del comune (dalla sigla della provincia e dalle tabelle fiscali), per le ricerche dei corsi."""
    found = resolve_comune(comune) or find_comune(comune)
    if not found:
        return None
    import yaml

    table = Path(__file__).resolve().parent / "data" / "fisco_2026.yaml"
    regions = (yaml.safe_load(table.read_text(encoding="utf-8")) or {}).get("regione_provincia") or {}
    key = next((r for r, provs in regions.items() if found["p"] in provs), None)
    return (_REGION_NAMES.get(key) or key.replace("_", " ").title()) if key else None
