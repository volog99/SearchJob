"""Tempi e km su strada con OSRM (spec Tragitto reale §2). Si inviano solo le coordinate del centro dei comuni.

Server predefinito: FOSSGIS (routing.openstreetmap.de), che ha profili veri per auto, bici e a piedi; il server
dimostrativo di OSRM ignora il profilo (ricerca riuso Fase 8). Al massimo 1 richiesta al secondo, cache permanente.
Mezzi pubblici: tempo da Transitous (`transit.py`, una coppia alla volta, cache di 90 giorni); se non si può
(stesso comune, errore, nessun collegamento, tetto del giorno) una stima dai km in auto. Errore o limite del server:
linea d'aria × 1,3, «stima», non salvata.
"""

import math
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import httpx
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from searchjob.commute import transit
from searchjob.commute.models import RouteCache
from searchjob.core.config import settings
from searchjob.jobs.geo import resolve_comune

DEFAULT_URL = "https://routing.openstreetmap.de"
PROFILES = {"auto": "routed-car", "bici": "routed-bike", "piedi": "routed-foot"}
MODES = ("auto", "bici", "piedi", "mezzi")
ATTRIBUTION = "© OpenStreetMap contributors · percorsi FOSSGIS/OSRM"
USER_AGENT = "SearchJob/1.0 (uso personale)"
MIN_GAP_S = 1.0
FALLBACK_FACTOR = 1.3
FALLBACK_KMH = {"auto": 50, "bici": 15, "piedi": 4.5}
TRANSIT_KMH_CITY, TRANSIT_KMH_OUT, TRANSIT_WAIT_MIN = 25, 40, 10

sleep = time.sleep  # sostituiti nei test (regola 5: modulo.variabile)
clock = time.monotonic
_last_request = 0.0


@dataclass(frozen=True)
class Route:
    km: float
    minutes: int
    estimate: bool
    mode: str
    source: str = "osrm"  # osrm | transitous: decide l'attribuzione mostrata


def make_client() -> httpx.Client:
    return httpx.Client(timeout=10, headers={"User-Agent": USER_AGENT})


def place_of(name: str | None) -> tuple[str, float, float] | None:
    found = resolve_comune(name)
    return (found["n"], found["lat"], found["lon"]) if found else None


def _haversine(a: dict[str, Any], b: dict[str, Any]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def _throttle() -> None:
    global _last_request
    wait = MIN_GAP_S - (clock() - _last_request) if _last_request else 0.0
    if wait > 0:
        sleep(wait)
    _last_request = clock()


def _fetch(a: dict[str, Any], b: dict[str, Any], mode: str, base_url: str, client: httpx.Client) -> tuple[float, float]:
    _throttle()
    url = f"{base_url.rstrip('/')}/{PROFILES[mode]}/route/v1/driving/{a['lon']},{a['lat']};{b['lon']},{b['lat']}"
    resp = client.get(url, params={"overview": "false"})
    resp.raise_for_status()
    best = resp.json()["routes"][0]
    return best["distance"] / 1000, best["duration"] / 60


def _save(session: Session, *rows: RouteCache) -> None:
    """Salva in cache; se un altro giro ha già salvato la stessa coppia (corsa), va bene così: niente 500."""
    for row in rows:
        session.merge(row)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()


def _road(session: Session, a: dict[str, Any], b: dict[str, Any], mode: str, base_url: str,
          client: httpx.Client, offline: bool = False) -> Route:
    cached = session.get(RouteCache, (a["cc"], b["cc"], mode))
    if cached:
        return Route(km=round(cached.km, 1), minutes=round(cached.minutes), estimate=False, mode=mode)
    try:
        if offline or not settings.ROUTING_ENABLED:  # lettura (GET) o E2E: nessuna richiesta di rete, solo la stima
            raise ValueError("routing spento")
        km, minutes = _fetch(a, b, mode, base_url, client)
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        km = _haversine(a, b) * FALLBACK_FACTOR  # coordinate già risolte (omonimi: «Castro (LE)»)
        return Route(km=round(km, 1), minutes=round(km / FALLBACK_KMH[mode] * 60), estimate=True, mode=mode)
    _save(session, RouteCache(origin_cc=a["cc"], dest_cc=b["cc"], mode=mode, km=km, minutes=minutes))
    return Route(km=round(km, 1), minutes=round(minutes), estimate=False, mode=mode)


def _transit_saved_recently(session: Session) -> list[datetime]:
    """Istanti dei tempi di Transitous salvati nelle ultime 24 ore (il tetto riparte da qui dopo un riavvio)."""
    from sqlmodel import col, select

    return list(session.exec(select(RouteCache.computed_at).where(
        col(RouteCache.mode) == "mezzi", col(RouteCache.computed_at) > transit.window_start())))


def _transit_wanted(session: Session, a: dict[str, Any], b: dict[str, Any], row: RouteCache | None) -> bool:
    """Si chiede a Transitous: tempo mancante o scaduto, comuni diversi, collegamento non escluso, tetto non pieno.
    Lo usano sia `route` sia `needs_computing`: una lettura (GET) non deve mai arrivare a una richiesta di rete."""
    if row is not None and transit.is_fresh(row.computed_at):
        return False
    return (a["cc"] != b["cc"] and settings.ROUTING_ENABLED and (a["cc"], b["cc"]) not in transit.no_link
            and transit.has_budget(lambda: _transit_saved_recently(session)))


def _transit(session: Session, a: dict[str, Any], b: dict[str, Any], client: httpx.Client,
             offline: bool = False) -> Route | None:
    """Tempo con i mezzi da Transitous (dalla cache se fresco); None: si usa la stima dai km in auto.
    `offline` (letture): mai una richiesta, qualunque cosa dica `_transit_wanted`."""
    row = session.get(RouteCache, (a["cc"], b["cc"], "mezzi"))
    if row is not None and transit.is_fresh(row.computed_at):
        return Route(km=round(row.km, 1), minutes=round(row.minutes), estimate=False, mode="mezzi", source="transitous")
    stale = Route(km=round(row.km, 1), minutes=round(row.minutes), estimate=True, mode="mezzi",
                  source="transitous") if row is not None else None  # scaduto: meglio della stima dai km
    if offline or not _transit_wanted(session, a, b, row):
        return stale
    if not transit.take_slot(lambda: _transit_saved_recently(session)):  # tetto preso da un'altra richiesta
        return stale
    try:
        minutes = transit.fetch_minutes(a, b, client)
    except (httpx.HTTPError, ValueError):
        return stale
    if minutes is None:
        transit.no_link.add((a["cc"], b["cc"]))
        return stale
    km = _haversine(a, b) * FALLBACK_FACTOR  # Transitous non dà i km dei mezzi: linea d'aria × 1,3, non mostrati
    _save(session, RouteCache(origin_cc=a["cc"], dest_cc=b["cc"], mode="mezzi", km=km, minutes=minutes,
                              computed_at=transit.now()))
    return Route(km=round(km, 1), minutes=round(minutes), estimate=False, mode="mezzi", source="transitous")


def needs_computing(session: Session, origin: str | None, dest: str | None, mode: str) -> bool:
    """I due comuni si riconoscono ma il percorso non è salvato: va chiesto al server (e salvato)."""
    a, b = resolve_comune(origin), resolve_comune(dest)
    road_mode = "auto" if mode == "mezzi" else mode
    if a is None or b is None or road_mode not in PROFILES:
        return False
    if mode == "mezzi":
        row = session.get(RouteCache, (a["cc"], b["cc"], "mezzi"))
        if _transit_wanted(session, a, b, row):
            return True
        if row is not None:
            return False  # tempo fresco, o scaduto senza modo di rinnovarlo: si legge senza rete
    return session.get(RouteCache, (a["cc"], b["cc"], road_mode)) is None


def route(session: Session, origin: str | None, dest: str | None, mode: str, *, base_url: str | None = None,
          client: httpx.Client | None = None, offline: bool = False) -> Route | None:
    """Percorso tra due comuni; None se uno dei due manca, è sconosciuto o ambiguo (mai un numero inventato).
    `offline` (rotte GET): solo cache e stima, mai una richiesta di rete, per costruzione."""
    a, b = resolve_comune(origin), resolve_comune(dest)
    if a is None or b is None or mode not in MODES:
        return None
    own = client is None
    client = client or make_client()
    try:
        found = _transit(session, a, b, client, offline) if mode == "mezzi" else None
        if found is not None:
            return found
        road = _road(session, a, b, "auto" if mode == "mezzi" else mode, base_url or DEFAULT_URL, client, offline)
    finally:
        if own:
            client.close()
    if mode != "mezzi":
        return road
    speed = TRANSIT_KMH_CITY if a["cc"] == b["cc"] else TRANSIT_KMH_OUT
    return Route(km=road.km, minutes=round(road.km / speed * 60 + TRANSIT_WAIT_MIN), estimate=True, mode="mezzi")


def table(session: Session, origin: str | None, dests: list[str | None], mode: str, *, base_url: str | None = None,
          client: httpx.Client | None = None, max_requests: int = 30, chunk: int = 50) -> int:
    """Calcolo in blocco a fine ricerca: un comune di partenza verso i comuni non ancora in cache, con `/table`
    (una richiesta ogni `chunk` destinazioni, al massimo `max_requests`, 1 al secondo). Restituisce i percorsi salvati."""
    road_mode = "auto" if mode == "mezzi" else mode
    a = resolve_comune(origin)
    if a is None or road_mode not in PROFILES or not settings.ROUTING_ENABLED:
        return 0
    from sqlmodel import col, select

    cached = set(session.exec(select(RouteCache.dest_cc).where(RouteCache.origin_cc == a["cc"],
                                                               col(RouteCache.mode) == road_mode)))
    todo: dict[str, dict[str, Any]] = {}
    for name in dests:
        b = resolve_comune(name)
        if b and b["cc"] not in todo and b["cc"] not in cached:  # una query sola (regola 61)
            todo[b["cc"]] = b
    targets, saved = list(todo.values()), 0
    own = client is None
    client = client or make_client()
    try:
        for start in range(0, min(len(targets), chunk * max_requests), chunk):
            part = targets[start:start + chunk]
            coords = ";".join(f"{c['lon']},{c['lat']}" for c in [a, *part])
            _throttle()
            try:
                resp = client.get(f"{(base_url or DEFAULT_URL).rstrip('/')}/{PROFILES[road_mode]}/table/v1/driving/{coords}",
                                  params={"sources": "0", "annotations": "duration,distance"})
                resp.raise_for_status()
                body = resp.json()
                durations, distances = body["durations"][0][1:], body["distances"][0][1:]
            except (httpx.HTTPError, KeyError, IndexError, ValueError):
                break  # server occupato: si riprova al prossimo giro, la scheda usa la stima
            rows = [RouteCache(origin_cc=a["cc"], dest_cc=b["cc"], mode=road_mode, km=metres / 1000, minutes=sec / 60)
                    for b, sec, metres in zip(part, durations, distances, strict=False)
                    if sec is not None and metres is not None]
            _save(session, *rows)
            saved += len(rows)
    finally:
        if own:
            client.close()
    return saved


def cached_minutes(session: Session, origin: str | None, dests: dict[Any, str | None], mode: str) -> dict[Any, int | None]:
    """Minuti già in cache per ogni destinazione (una sola query): None se non calcolati. Mezzi: il tempo di
    Transitous (anche scaduto), altrimenti la stima dai km in auto."""
    from sqlmodel import col, select

    road_mode = "auto" if mode == "mezzi" else mode
    a = resolve_comune(origin)
    if a is None:
        return dict.fromkeys(dests)
    rows = {(r.dest_cc, r.mode): r for r in session.exec(select(RouteCache).where(
        RouteCache.origin_cc == a["cc"], col(RouteCache.mode).in_({road_mode, mode})))}
    out: dict[Any, int | None] = {}
    for key, name in dests.items():
        b = resolve_comune(name)
        timed = rows.get((b["cc"], "mezzi")) if b and mode == "mezzi" else None
        row = rows.get((b["cc"], road_mode)) if b else None
        if timed is not None:
            out[key] = round(timed.minutes)
        elif row is None:
            out[key] = None
        elif mode == "mezzi":
            speed = TRANSIT_KMH_CITY if a["cc"] == b["cc"] else TRANSIT_KMH_OUT  # type: ignore[index]
            out[key] = round(round(row.km, 1) / speed * 60 + TRANSIT_WAIT_MIN)
        else:
            out[key] = round(row.minutes)
    return out
