"""Raccomandazione del modello per un ruolo, tra quelli dei provider collegati."""

import math
from typing import Literal

from pydantic import BaseModel, Field
from pydantic.json_schema import SkipJsonSchema

from searchjob.ai.catalog import ModelInfo

Level = Literal["economico", "bilanciato", "qualita"]
_WEIGHTS: dict[str, tuple[float, float]] = {"economico": (1, 6), "bilanciato": (2, 1), "qualita": (3, 0)}
_USAGE_WEIGHT: dict[str, float] = {"economico": 3, "bilanciato": 1, "qualita": 0}  # peso del «consumo»


class RoleRequirements(BaseModel):
    category: str
    vision: bool = False
    tool_use: bool = False
    web_search: bool = False
    min_context: int = 0
    level: Literal["economico", "bilanciato", "qualita"] | None = None  # forza il livello per ruoli di massa


class Recommendation(BaseModel):
    best: ModelInfo | None
    value: ModelInfo | None
    free: ModelInfo | None
    reason: str
    # con l'abbonamento: i gratuiti dal punteggio più alto, l'ordine della riserva (non va alle API)
    ranked: SkipJsonSchema[list[ModelInfo]] = Field(default=[], exclude=True)


def _fits(m: ModelInfo, req: RoleRequirements) -> bool:
    return ((not req.vision or m.vision) and (not req.tool_use or m.tool_use)
            and (not req.web_search or m.web_search) and m.context >= req.min_context)


def recommend(req: RoleRequirements, available: list[ModelInfo], level: Level,
              subscription_level: Level | None = None) -> Recommendation:
    """`subscription_level`: il livello da usare se tra i candidati c'è l'abbonamento (lavori automatici); chi ha
    scelto «qualita» resta su quella, e senza abbonamento non cambia nulla."""
    candidates = [m for m in available if _fits(m, req)]
    if not candidates:
        return Recommendation(best=None, value=None, free=None,
                              reason="Nessun modello collegato soddisfa i requisiti di questo ruolo")
    # Con l'abbonamento si sceglie tra i modelli gratuiti (abbonamento e PC), prima delle chiavi a pagamento
    subscription = any(m.usage is not None for m in candidates)
    pool = [m for m in candidates if m.price_out == 0] if subscription else candidates
    if subscription and subscription_level and level != "qualita":
        level = subscription_level
    wq, wp = _WEIGHTS[level]

    def q(m: ModelInfo) -> int:
        return m.quality.get(req.category, 0)

    def score(m: ModelInfo) -> float:
        return q(m) * wq - math.log10(1 + m.price_out) * wp - (m.usage or 0) * _USAGE_WEIGHT[level]

    best = max(pool, key=score)
    value = max(pool, key=lambda m: q(m) / (1 + m.price_out + (m.usage or 0)))
    free_list = [m for m in candidates if m.local or m.price_out == 0]
    free = max(free_list, key=score) if free_list else None
    reason = f"{best.id}: qualità {q(best)}/10 per {req.category}, " + (
        "gratuito" if best.price_out == 0 else f"{best.price_out:g} €/Mtok in uscita")
    return Recommendation(best=best, value=value, free=free, reason=reason,
                          ranked=sorted(pool, key=score, reverse=True) if subscription else [])
