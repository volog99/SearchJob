"""Filtri comuni delle bacheche di lavoro da remoto (T8, spec 2026-11-11 §5.3): Italia o Europa, lingua, ruoli.
Il filtro sta da noi: le API sono pubbliche e mondiali."""

import re
from datetime import UTC, datetime

from searchjob.jobs.geo import find_comune
from searchjob.jobs.sources.base import SearchQuery, expand_roles, matches_roles

MAX_PER_SOURCE = 100
_OPEN = re.compile(r"\b(italy|italia|europe|europa|emea|eu|worldwide|anywhere|global|everywhere)\b", re.I)
_REMOTE = re.compile(r"remote|remoto|homeoffice|home office|telelavoro", re.I)
_DE = re.compile(r"\b(und|der|die|das|wir|sie|mit|für|ist|unser|unsere|du|bist|dich|nicht|bei|ein|eine|auf|zu)\b", re.I)
_EN_IT = re.compile(r"\b(and|the|with|for|our|you|we|e|il|la|per|con|che|del)\b", re.I)


def europe_ok(location: str | None, *, remote: bool = False) -> bool:
    """Annuncio aperto a chi vive in Italia: Italia/Europa/mondo, un comune italiano, o da remoto senza luogo."""
    text = (location or "").strip()
    if not text:
        return remote
    if _OPEN.search(text) or find_comune(text):
        return True
    return remote and bool(_REMOTE.search(text))


def mostly_german(text: str | None) -> bool:
    """Lingua: si tengono italiano e inglese; un testo con molte parole tedesche si salta."""
    body = text or ""
    return len(_DE.findall(body)) > max(2, len(_EN_IT.findall(body)))


def wanted(title: str | None, query: SearchQuery) -> bool:
    return matches_roles(title, expand_roles(query.roles)) if query.roles else True


def iso_from_epoch(value: object) -> str | None:
    try:
        return datetime.fromtimestamp(int(str(value)), UTC).date().isoformat()
    except (TypeError, ValueError, OSError):
        return None
