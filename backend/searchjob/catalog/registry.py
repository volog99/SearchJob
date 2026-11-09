"""Registro dei cataloghi (spec Selezione rapida §3): ogni tipo ha un caricatore e la stessa ricerca."""

import logging
import re
import threading
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

log = logging.getLogger(__name__)
SystemSearch = Literal["locale", "web", "fonti"] | None


class CatalogItem(BaseModel):
    id: str
    label: str
    description: str = ""
    group: str | None = None
    icon: str | None = None
    tags: list[str] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)


class CatalogPage(BaseModel):
    items: list[CatalogItem]
    total: int
    system_search: SystemSearch = None


@dataclass
class Entry:
    item: CatalogItem
    keywords: list[str] = field(default_factory=list)
    admin_only: bool = False
    _text: str | None = field(default=None, repr=False)

    def text(self) -> str:
        if self._text is None:
            parts = [self.item.label, self.item.group or "", self.item.description, *self.keywords]
            self._text = " " + fold(" ".join(parts)) + " "
        return self._text


@dataclass
class _Type:
    loader: Callable[[], Iterable[Entry]]
    system_search: SystemSearch


_types: dict[str, _Type] = {}
_builtin_done = False
_builtin_lock = threading.RLock()


def fold(text: str) -> str:
    """Minuscole, senza accenti, solo lettere e cifre separate da uno spazio."""
    s = unicodedata.normalize("NFD", (text or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def register(tipo: str, loader: Callable[[], Iterable[Entry]], *, system_search: SystemSearch = None) -> None:
    _types[tipo] = _Type(loader, system_search)


def unregister(tipo: str) -> None:
    _types.pop(tipo, None)


def _ensure_builtin() -> None:
    global _builtin_done
    with _builtin_lock:  # due richieste all'avvio: la seconda aspetta, non vede un registro vuoto
        if not _builtin_done:
            from searchjob.catalog import builtin

            builtin.register_builtin()
            _builtin_done = True  # solo dopo: se fallisce, il prossimo accesso riprova


def types() -> list[str]:
    _ensure_builtin()
    return sorted(_types)


def system_search_mode(tipo: str) -> SystemSearch:
    _ensure_builtin()
    return _types[tipo].system_search


def entries(tipo: str, *, admin: bool = False) -> list[Entry]:
    """Tutte le voci del tipo (KeyError se il tipo non esiste). File illeggibile → nessuna voce."""
    _ensure_builtin()
    spec = _types[tipo]
    try:
        found = list(spec.loader())
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        log.warning("Catalogo %s non leggibile: %s", tipo, exc)
        return []
    return [e for e in found if admin or not e.admin_only]


def _rank(entry: Entry, q: str) -> int:
    label = fold(entry.item.label)
    keys = [fold(k) for k in entry.keywords]
    if label == q:
        return 0
    if q in keys:
        return 1
    if label.startswith(q):
        return 2
    if any(k.startswith(q) for k in keys):
        return 3
    return 4


def _matches(entry: Entry, filters: dict[str, str]) -> bool:
    return all(str(entry.item.data.get(k, "")).lower() == v.lower() for k, v in filters.items() if v)


def query(tipo: str, q: str = "", limit: int = 50, filters: dict[str, str] | None = None,
          admin: bool = False) -> CatalogPage:
    """Voci che contengono tutte le parole di `q` (senza accenti, anche nei sinonimi), le più vicine prima."""
    found = [e for e in entries(tipo, admin=admin) if _matches(e, filters or {})]
    folded = fold(q)
    if folded:
        words = folded.split()
        found = [e for e in found if all(f" {w}" in e.text() for w in words)]
        found.sort(key=lambda e: _rank(e, folded))
    return CatalogPage(items=[e.item for e in found[:max(limit, 0)]], total=len(found),
                       system_search=_types[tipo].system_search)
