"""Punteggio di un corso (spec funzioni utili §2.8), tutto in locale: un dato assente vale neutro, mai zero."""

from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from searchjob.affinity import model
from searchjob.jobs.geo import distance_km

NEUTRAL = 0.5
PARTS = ("pertinenza", "prezzo", "modalita", "certificato", "durata", "scadenza")


class CourseScore(BaseModel):
    total: float
    parts: dict[str, float]
    excluded: bool = False  # iscrizioni scadute


@dataclass(frozen=True)
class Context:
    today: date
    town: str | None = None
    radius_km: int | None = None  # None = ovunque
    missing: tuple[str, ...] = ()  # competenze che mancano


@lru_cache(maxsize=1)
def weights() -> dict[str, Any]:
    return yaml.safe_load((Path(__file__).parent / "data" / "pesi.yaml").read_text(encoding="utf-8"))


def _pertinence(title: str, missing: tuple[str, ...]) -> float:
    if not missing or not model.available():
        return NEUTRAL
    vectors = model.encode([title, *missing])
    return round(float(max(0.0, min(1.0, (vectors[1:] @ vectors[0]).max()))), 3)


def _price(item: Any) -> float:
    if item.free:
        return 1.0
    if item.price_eur is None:
        return NEUTRAL
    return round(1 / (1 + item.price_eur / weights()["prezzo_medio_eur"]), 3)


def _mode(item: Any, ctx: Context) -> float:
    if item.mode == "online":
        return 1.0
    if item.mode is None or not item.place:
        return NEUTRAL
    km = distance_km(ctx.town, item.place)
    if km is None:
        return NEUTRAL
    return 1.0 if ctx.radius_km is None or km <= ctx.radius_km else 0.0


def score(item: Any, ctx: Context) -> CourseScore:
    """`item`: un `CourseItem` o una riga salvata."""
    w = weights()
    parts = {
        "pertinenza": _pertinence(item.title, ctx.missing),
        "prezzo": _price(item),
        "modalita": _mode(item, ctx),
        "certificato": 1.0 if item.certificate else NEUTRAL,
        "durata": NEUTRAL if item.hours is None else round(1 / (1 + item.hours / w["ore_medie"]), 3),
        "scadenza": 1.0 if item.deadline else NEUTRAL,
    }
    total = sum(parts[p] * w[p] for p in PARTS) / sum(w[p] for p in PARTS)
    return CourseScore(total=round(total, 3), parts=parts,
                       excluded=bool(item.deadline and item.deadline < ctx.today))
