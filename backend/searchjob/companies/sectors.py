"""Ruoli del profilo → settori → tag OpenStreetMap e tipi di Google Places (senza AI)."""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from searchjob.jobs.sources.base import expand_roles

DATA = Path(__file__).parent / "data" / "sectors.yaml"


@dataclass(frozen=True)
class Sector:
    key: str
    nome: str
    osm: tuple[str, ...]
    places: tuple[str, ...]
    web: str


@lru_cache(maxsize=1)
def _data() -> dict[str, Any]:
    return yaml.safe_load(DATA.read_text(encoding="utf-8"))


def sector(key: str) -> Sector | None:
    item = _data().get(key)
    if not item:
        return None
    return Sector(key, item["nome"], tuple(item["osm"]), tuple(item.get("places") or []), item["web"])


def all_sectors() -> list[Sector]:
    return [s for k in _data() if (s := sector(k))]


def sectors_for(profile: Any) -> list[Sector]:
    """Settori dai ruoli cercati (con i sinonimi ESCO) e dai settori preferiti. Profilo vuoto → nessuno."""
    from searchjob.jobs.search import build_query  # import ritardato

    text = " ".join(expand_roles(build_query(profile).roles)).lower()
    wanted = " ".join((profile.preferences or {}).get("sectors_wanted") or []).lower()
    return [s for s in all_sectors()
            if any(p in text for p in _data()[s.key]["parole"]) or (wanted and s.nome.lower() in wanted)]
