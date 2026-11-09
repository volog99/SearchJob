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
    if not a or not b:
        return None
    lat1, lon1, lat2, lon2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))
