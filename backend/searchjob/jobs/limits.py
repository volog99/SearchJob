"""Limiti della lettura delle fonti (spec Fonti intelligenti §8): interruttori, portali vietati, catalogo API.

Il blocco della rete privata e i limiti delle API restano sempre attivi: qui non c'è modo di spegnerli."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from sqlmodel import Session

from searchjob.core import audit
from searchjob.settings.service import get_settings, update_settings

DATA = Path(__file__).parent / "data"
SENSITIVE = ("respect_robots",)
WARNING = ("Leggere questi siti viola i loro termini d'uso: rischi il blocco del tuo indirizzo IP o "
           "dell'account. Confermi di voler spegnere la protezione?")


@dataclass(frozen=True)
class Limits:
    moderate_rate: bool = True
    confirm_cost: bool = True
    respect_robots: bool = True
    blocked_list: bool = True  # senza `Limits` esplicito vale la regola più severa; nelle impostazioni parte spenta
    request_pace_seconds: float = 2.0
    site_pace: dict[str, float] = field(default_factory=dict)
    local_pages_per_run: int = 10  # pagine lette con il modello locale per giro (~1 min di GPU l'una, spec §4b)
    rendered_pages_per_run: int = 10  # pagine lette col browser per giro (Chromium, spec js-formati §4)


class NeedsConfirmation(Exception):
    """Spegnere un interruttore delicato senza `conferma`."""


def limits(session: Session) -> Limits:
    s = get_settings(session)
    return Limits(moderate_rate=s.moderate_rate, confirm_cost=s.confirm_ai_cost,
                  respect_robots=s.respect_robots, blocked_list=s.blocked_list,
                  request_pace_seconds=s.request_pace_seconds, site_pace=dict(s.site_pace or {}),
                  local_pages_per_run=s.local_pages_per_run, rendered_pages_per_run=s.rendered_pages_per_run)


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


LIMITS_PLACE = "Impostazioni → Fonti annunci → Limiti"


@dataclass
class Round:
    """Un giro di ricerca di un profilo: pagine lette con il modello locale e col browser, fonti rinviate al giro
    dopo (per il tetto del modello locale o per quello del browser)."""
    cap: int
    used: int = 0
    deferred: list[str] = field(default_factory=list)
    rendered_cap: int = 10
    rendered_used: int = 0
    rendered_deferred: list[str] = field(default_factory=list)
    browser_full: bool = False  # la prossima fonte rinviata lo è per il tetto del browser (`refuse_render`)

    def deferred_reason(self) -> str:
        if self.cap <= 0:
            return f"Lettura con il modello locale spenta (tetto 0 in {LIMITS_PLACE})"
        return f"Tetto di {self.cap} pagine lette con il modello locale raggiunto in questo giro"

    def rendered_reason(self) -> str:
        if self.rendered_cap <= 0:
            return f"Lettura col browser spenta (tetto 0 in {LIMITS_PLACE})"
        return f"Tetto di {self.rendered_cap} pagine lette col browser raggiunto in questo giro"

    def note(self) -> str | None:
        """Riga informativa del giro (non un errore): quali fonti aspettano e perché."""
        parts = []
        for names, reason, off in ((self.deferred, self.deferred_reason(), self.cap <= 0),
                                   (self.rendered_deferred, self.rendered_reason(), self.rendered_cap <= 0)):
            if names:
                parts.append(f"{reason}: {'non lette' if off else 'al prossimo giro'} {', '.join(names)}")
        return "; ".join(parts) or None


def apply_pace(lim: Limits) -> None:
    """Pausa tra le richieste allo stesso sito, scelta dall'utente: vale per le fonti e per Indeed."""
    from searchjob.jobs.sources import (
        jsonld,  # import ritardato: le fonti caricano questo modulo
    )
    from searchjob.jobs.sources.jobspy import indeed

    for limiter in (jsonld.limiter, indeed.limiter):
        limiter.set_pace(lim.request_pace_seconds, lim.site_pace)


_round: ContextVar[Round | None] =ContextVar("local_pages_round", default=None)


@contextmanager
def search_round(session: Session) -> Iterator[Round]:
    """Un giro di ricerca: da qui si contano le pagine lette con il modello locale (tetto `local_pages_per_run`) e
    col browser (tetto `rendered_pages_per_run`), per profilo e per giro."""
    lim = limits(session)
    apply_pace(lim)
    current = Round(cap=max(0, lim.local_pages_per_run), rendered_cap=max(0, lim.rendered_pages_per_run))
    token = _round.set(current)
    try:
        yield current
    finally:
        _round.reset(token)


def local_room() -> bool:
    """C'è posto per un'altra pagina con il modello locale? Fuori da un giro (anteprime, letture a mano) sempre."""
    current = _round.get()
    return current is None or current.used < current.cap


def local_off() -> bool:
    """In questo giro il modello locale è spento (tetto 0)?"""
    current = _round.get()
    return current is not None and current.cap <= 0


def deferred_reason() -> str:
    current = _round.get()
    return current.deferred_reason() if current else ""


def use_local_page() -> None:
    """Il modello locale ha letto davvero una pagina: conta nel tetto del giro."""
    current = _round.get()
    if current is not None:
        current.used += 1


def defer(name: str) -> None:
    """Una fonte rinviata al giro dopo: finisce nella nota del giro (col motivo del tetto che l'ha fermata)."""
    current = _round.get()
    if current is not None:
        (current.rendered_deferred if current.browser_full else current.deferred).append(name)
        current.browser_full = False


def render_room() -> bool:
    """C'è posto per un'altra pagina col browser? Fuori da un giro (anteprime, letture a mano) sempre."""
    current = _round.get()
    return current is None or current.rendered_used < current.rendered_cap


def refuse_render() -> str:
    """Il tetto del browser è pieno: la fonte che lo chiede aspetta il giro dopo; restituisce il motivo."""
    current = _round.get()
    if current is None:
        return ""
    current.browser_full = True
    return current.rendered_reason()


def use_rendered_page() -> None:
    """Il browser ha letto davvero una pagina: conta nel tetto del giro."""
    current = _round.get()
    if current is not None:
        current.rendered_used += 1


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
