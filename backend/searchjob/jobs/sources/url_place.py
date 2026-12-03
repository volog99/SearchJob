"""Luogo di un annuncio letto dal suo indirizzo, per scartare quelli troppo lontani prima di scaricarli (T9).

Il catalogo delle agenzie dice dove sta il luogo con un'espressione che ha il gruppo `luogo`:
- `luogo_tipo: comune` (predefinito): il gruppo comincia con il comune («dalmine-bergamo-addetto-…»);
- `luogo_tipo: provincia`: il gruppo finisce con la provincia («…-telgate-bergamo»): conta il capoluogo, con margine.
Nel dubbio si tiene: un luogo che non si riconosce (o comuni omonimi) non scarta mai l'annuncio."""

import re
from typing import Any
from urllib.parse import urlsplit

from searchjob.jobs import geo

MARGIN_KM = {"comune": 10, "provincia": 50}  # il dettaglio scaricato si filtra poi con il comune vero
MAX_WORDS = 4


def _resolve(words: list[str], from_end: bool) -> dict[str, Any] | None:
    """Il comune più lungo (fino a MAX_WORDS parole) all'inizio o alla fine delle parole."""
    for n in range(min(MAX_WORDS, len(words)), 0, -1):
        part = words[-n:] if from_end else words[:n]
        if found := geo.resolve_comune(" ".join(part)):
            return found
    return None


def origin(zone: str | None, radius_km: int | None) -> dict[str, Any] | None:
    """Comune di partenza, solo se zona e raggio ci sono e la zona è un comune riconosciuto."""
    return geo.resolve_comune(zone) if zone and radius_km else None


def too_far(url: str, cfg: dict[str, Any], start: dict[str, Any] | None, radius_km: int | None) -> bool:
    if not start or not radius_km or not cfg.get("luogo"):
        return False
    match = re.search(cfg["luogo"], urlsplit(url).path)
    if not match or not match.group("luogo"):
        return False
    kind = cfg.get("luogo_tipo") or "comune"
    words = [w for w in re.split(r"[-_]+", match.group("luogo").lower()) if w]
    place = _resolve(words, from_end=kind == "provincia")
    return place is not None and geo.km_between(start, place) > radius_km + MARGIN_KM[kind]
