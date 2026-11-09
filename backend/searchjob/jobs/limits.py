"""Limiti della lettura delle fonti (spec Fonti intelligenti §8): interruttori, portali vietati, catalogo API.

Il blocco della rete privata e i limiti delle API restano sempre attivi: qui non c'è modo di spegnerli."""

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


class NeedsConfirmation(Exception):
    """Spegnere un interruttore delicato senza `conferma`."""


def limits(session: Session) -> Limits:
    s = get_settings(session)
    return Limits(moderate_rate=s.moderate_rate, confirm_cost=s.confirm_ai_cost,
                  respect_robots=s.respect_robots, blocked_list=s.blocked_list)


def update_limits(session: Session, changes: dict[str, bool], *, who: str, confirm: bool) -> Limits:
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
