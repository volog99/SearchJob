"""Limiti della lettura delle fonti (spec Fonti intelligenti §8): interruttori, portali vietati, catalogo API.

Il blocco della rete privata e i limiti delle API restano sempre attivi: qui non c'è modo di spegnerli."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from sqlmodel import Session

from searchjob.core import audit
from searchjob.settings.service import get_settings, update_settings

DATA = Path(__file__).parent / "data"
SENSITIVE = ("respect_robots", "blocked_list")
WARNING = ("Leggere questi siti viola i loro termini d'uso: rischi il blocco del tuo indirizzo IP o "
           "dell'account. Confermi di voler spegnere la protezione?")


@dataclass(frozen=True)
class Limits:
    moderate_rate: bool = True
    confirm_cost: bool = True
    respect_robots: bool = True
    blocked_list: bool = True
    local_pages_per_run: int = 10  # pagine lette con il modello locale per giro (~1 min di GPU l'una, spec §4b)


class NeedsConfirmation(Exception):
    """Spegnere un interruttore delicato senza `conferma`."""


def limits(session: Session) -> Limits:
    s = get_settings(session)
    return Limits(moderate_rate=s.moderate_rate, confirm_cost=s.confirm_ai_cost,
                  respect_robots=s.respect_robots, blocked_list=s.blocked_list,
                  local_pages_per_run=s.local_pages_per_run)


def update_limits(session: Session, changes: dict[str, Any], *, who: str, confirm: bool) -> Limits:
    """Spegnere robots o lista dei portali richiede conferma e lascia una voce nel registro di audit."""
    current = limits(session)
    turned_off = [k for k in SENSITIVE if changes.get(k) is False and getattr(current, k)]
    if turned_off and not confirm:
        raise NeedsConfirmation(WARNING)
    fields = {("confirm_ai_cost" if k == "confirm_cost" else k): v for k, v in changes.items()}
    for key in turned_off:
        audit.record(session, who, "interruttore", detail={"interruttore": key, "valore": False})
    update_settings(session, fields)  # salva anche le voci di audit
    return limits(session)


_local_left: ContextVar[list[int] | None] = ContextVar("local_pages_left", default=None)


@contextmanager
def search_round(session: Session) -> Iterator[None]:
    """Un giro di ricerca: da qui si contano le pagine lette con il modello locale (tetto `local_pages_per_run`)."""
    token = _local_left.set([max(0, limits(session).local_pages_per_run)])
    try:
        yield
    finally:
        _local_left.reset(token)


def take_local_page() -> bool:
    """Prenota una pagina da leggere con il modello locale in questo giro. False se il tetto è raggiunto: la pagina
    aspetta il giro dopo. Fuori da un giro di ricerca (anteprime, letture a mano) non c'è tetto."""
    left = _local_left.get()
    if left is None:
        return True
    if left[0] <= 0:
        return False
    left[0] -= 1
    return True


@lru_cache(maxsize=1)
def blocked_portals() -> dict[str, Any]:
    return yaml.safe_load((DATA / "blocked_portals.yaml").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def api_catalog() -> dict[str, Any]:
    return yaml.safe_load((DATA / "api_catalog.yaml").read_text(encoding="utf-8"))


def listed_domains() -> tuple[str, ...]:
    """Domini della lista dei termini d'uso (quella che l'utente può spegnere)."""
    return tuple(d for p in blocked_portals()["lista"] for d in (p["dominio"], *p.get("altri", [])))


def blocked_domains(lim: Limits | None = None) -> tuple[str, ...]:
    """Domini da non leggere: quelli vietati sempre, più la lista dei termini d'uso se è accesa."""
    always = tuple(blocked_portals()["sempre"])
    return always + listed_domains() if lim is None or lim.blocked_list else always
