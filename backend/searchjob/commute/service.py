"""Costo del tragitto e netto reale (spec Tragitto reale §2): nessuna AI, preferenze tutte facoltative."""

import re
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session

from searchjob.commute import fuel, routing, transit
from searchjob.jobs.salary import posting_net
from searchjob.profiles import Preferences
from searchjob.settings.service import get_settings

WORK_DAYS = 21
_REMOTE = re.compile(r"\b(full[\s-]?remote|100\s?%\s?(da\s)?remot\w*|completamente\s+da\s+remoto|"
                     r"interamente\s+da\s+remoto|solo\s+da\s+remoto)\b", re.I)  # «anche da remoto 2 giorni» = ibrido


class CommuteOut(BaseModel):
    minutes: int | None = None
    km: float | None = None
    mode: str | None = None
    estimate: bool = False
    remote: bool = False
    monthly_cost: float | None = None
    net: float | None = None
    real_net: float | None = None
    monthly_hours: float | None = None
    reason: str | None = None  # perché manca il tempo («Comune sconosciuto», «indica il tuo comune»)
    attribution: str = routing.ATTRIBUTION
    attribution_url: str | None = None  # link da mostrare (Transitous chiede il link alle sue fonti)
    pending: bool = False  # percorso non ancora salvato: lo calcola il POST


def monthly_cost(route: routing.Route, prefs: Preferences, fuel_avg: float | None = None) -> float | None:
    """€ al mese andata e ritorno; None se mancano i dati per calcolarlo (consumo, prezzo o abbonamento)."""
    days = prefs.work_days_month or WORK_DAYS
    if route.mode in ("bici", "piedi"):
        return 0.0
    if route.mode == "mezzi":
        return prefs.transit_pass_eur
    price = prefs.fuel_price if prefs.fuel_price is not None else fuel_avg  # a mano, altrimenti media MASE
    if prefs.fuel_per_100km is None or price is None:
        return None
    return round(route.km * 2 * days * prefs.fuel_per_100km / 100 * price + (prefs.tolls_parking_eur or 0), 2)


def real_net(net: float | None, cost: float | None) -> float | None:
    return round(net - cost, 2) if net is not None and cost is not None else None


def is_remote(posting: Any) -> bool:
    return bool(_REMOTE.search(f"{posting.title or ''} {posting.location or ''} {posting.description or ''}"))


def origin_of(profile: Any) -> str | None:
    prefs = Preferences.model_validate(profile.preferences or {})
    location = ((profile.sheet or {}).get("basics") or {}).get("location") or {}
    return location.get("city") or prefs.zone  # il comune dell'utente; la zona di ricerca solo come ripiego


def commute_for(session: Session, profile: Any, posting: Any, *, base_url: str | None = None,
                client: Any = None, read_only: bool = False) -> CommuteOut:
    """Con `read_only` (rotte GET) legge solo i percorsi salvati: se manca, `pending` (nessuna rete né scrittura)."""
    prefs = Preferences.model_validate(profile.preferences or {})
    net_result = posting_net(posting)
    net = round(net_result.value, 2) if net_result else None
    if is_remote(posting):
        return CommuteOut(remote=True, net=net, real_net=net, monthly_cost=0.0)
    origin = origin_of(profile)
    if not origin:
        return CommuteOut(net=net, reason="Indica il tuo comune nella scheda o nelle Preferenze")
    mode = prefs.commute_mode or "auto"
    if routing.resolve_comune(origin) is None:
        return CommuteOut(net=net, mode=mode, reason="Il tuo comune non è riconosciuto: controllalo nella scheda")
    if read_only and routing.needs_computing(session, origin, posting.comune or posting.location, mode):
        return CommuteOut(net=net, mode=mode, pending=True)
    route = routing.route(session, origin, posting.comune or posting.location, mode,
                          base_url=base_url or get_settings(session).routing_url, client=client, offline=read_only)
    if route is None:
        return CommuteOut(net=net, mode=mode, reason="Tempo non calcolato: comune dell'annuncio non riconosciuto")
    avg = None if prefs.fuel_type == "elettrico" else fuel.average(session, prefs.fuel_type)
    cost = monthly_cost(route, prefs, fuel_avg=avg.price if avg else None)
    days = prefs.work_days_month or WORK_DAYS
    timed = route.source == "transitous"  # Transitous non dà i km dei mezzi: non se ne mostrano di inventati
    return CommuteOut(minutes=route.minutes, km=None if timed else route.km, mode=mode, estimate=route.estimate,
                      monthly_cost=cost, net=net, real_net=real_net(net, cost),
                      monthly_hours=round(route.minutes * 2 * days / 60, 1),
                      attribution=transit.ATTRIBUTION if timed else routing.ATTRIBUTION,
                      attribution_url=transit.SOURCES_URL if timed else None)



def precompute(session: Session, profile: Any, postings: list[Any], *, max_requests: int = 30,
               client: Any = None) -> int:
    """A fine ricerca: tempi in blocco per i comuni degli annunci (limite di richieste per giro, 1 al secondo)."""
    prefs = Preferences.model_validate(profile.preferences or {})
    base_url = get_settings(session).routing_url
    return routing.table(session, origin_of(profile), [p.comune or p.location for p in postings if not is_remote(p)],
                         prefs.commute_mode or "auto", base_url=base_url, client=client, max_requests=max_requests)


def minutes_for(session: Session, profile: Any, postings: dict[Any, Any]) -> dict[Any, int | None]:
    """Minuti già calcolati per ogni annuncio (per il filtro «entro N minuti»): nessuna richiesta di rete."""
    remote = {k for k, p in postings.items() if is_remote(p)}
    found = minutes_to(session, profile, {k: p.comune or p.location for k, p in postings.items() if k not in remote})
    return {**found, **dict.fromkeys(remote, 0)}


def minutes_to(session: Session, profile: Any, places: dict[Any, str | None]) -> dict[Any, int | None]:
    """Minuti già in cache dal comune dell'utente verso ogni comune (annunci, aziende): nessuna richiesta di rete."""
    prefs = Preferences.model_validate(profile.preferences or {})
    return routing.cached_minutes(session, origin_of(profile), places, prefs.commute_mode or "auto")


def place_of(name: str | None) -> tuple[str, float, float] | None:
    """Nome, latitudine e longitudine del centro del comune («Bologna, Interporto» → Bologna); omonimi senza sigla:
    None, come per il tragitto."""
    return routing.place_of(name)
