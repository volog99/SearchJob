"""Tempi con i mezzi pubblici da Transitous (MOTIS 2, `GET /api/v6/plan`; piano fonti-mappa F1).

Regole d'uso (transitous.org/api, lette il 05/12/2026): progetto open source e non commerciale, `User-Agent` con
nome, versione e contatto, link visibile a transitous.org/sources con l'attribuzione OSM, oltre 720 `/plan` in 24 ore
va concordato, mai il server di staging. Quindi: solo i centroidi dei comuni arrotondati a 3 decimali (mai indirizzi
o dati del profilo), 1 richiesta al secondo, al massimo `DAILY_CAP` al giorno, una sola coppia alla volta (mai in
blocco). La risposta è un dato non fidato: vale solo una durata numerica plausibile.
"""

import time
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from importlib import metadata
from typing import Any

import httpx

from searchjob.core.clock import ROME, today_rome

URL = "https://api.transitous.org/api/v6/plan"
SOURCES_URL = "https://transitous.org/sources/"
ATTRIBUTION = "© OpenStreetMap contributors · orari dei mezzi Transitous"
MIN_GAP_S = 1.0
DAILY_CAP = 500  # sotto le 720 al giorno oltre le quali Transitous chiede di accordarsi
MAX_SECONDS = 6 * 3600  # una durata oltre 6 ore non è un tragitto casa-lavoro: risposta scartata
FRESH_FOR = timedelta(days=90)  # gli orari cambiano: dopo 90 giorni il tempo si richiede


def _version() -> str:
    try:
        return metadata.version("searchjob")
    except metadata.PackageNotFoundError:
        return "0.1.0"


USER_AGENT = f"SearchJob/{_version()} (+https://github.com/volog99/SearchJob)"  # nessuna email

sleep = time.sleep  # sostituiti nei test (regola 5: modulo.variabile)
clock = time.monotonic


def now() -> datetime:
    return datetime.now(UTC)


_last_request = 0.0
_calls: dict[date, int] = {}  # richieste del giorno (Roma); il primo conteggio parte da quelle salvate oggi
no_link: set[tuple[str, str]] = set()  # coppie di comuni senza collegamento: non si richiedono fino al riavvio


def reset() -> None:
    """Svuota lo stato in memoria (test)."""
    global _last_request
    _last_request = 0.0
    _calls.clear()
    no_link.clear()


def departure(at: datetime) -> datetime:
    """Primo giorno feriale dopo oggi (Roma) alle 08:00 di Roma, in UTC."""
    day = at.astimezone(ROME).date() + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return datetime(day.year, day.month, day.day, 8, tzinfo=ROME).astimezone(UTC)


def is_fresh(computed_at: datetime) -> bool:
    stamp = computed_at if computed_at.tzinfo else computed_at.replace(tzinfo=UTC)  # SQLite: senza fuso = UTC
    return now() - stamp < FRESH_FOR


def day_start() -> datetime:
    """Mezzanotte di oggi a Roma, in UTC (per contare i tempi salvati oggi)."""
    local = now().astimezone(ROME)
    return local.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)


def has_budget(saved_today: Callable[[], int]) -> bool:
    """C'è ancora posto nel tetto di oggi (senza prenderlo)."""
    day = today_rome(now())
    if day not in _calls:
        _calls.clear()
        _calls[day] = saved_today()
    return _calls[day] < DAILY_CAP


def _throttle() -> None:
    global _last_request
    wait = MIN_GAP_S - (clock() - _last_request) if _last_request else 0.0
    if wait > 0:
        sleep(wait)
    _last_request = clock()


def _place(c: dict[str, Any]) -> str:
    return f"{c['lat']:.3f},{c['lon']:.3f}"


def _duration(item: Any) -> float | None:
    value = item.get("duration") if isinstance(item, dict) else None
    if isinstance(value, bool) or not isinstance(value, int | float) or not 0 < value <= MAX_SECONDS:
        return None
    return float(value)


def fetch_minutes(a: dict[str, Any], b: dict[str, Any], client: httpx.Client) -> float | None:
    """Minuti dell'itinerario più breve tra i centroidi di due comuni; None se non c'è collegamento.
    Errori di rete o risposta malformata: eccezione (httpx.HTTPError o ValueError), il chiamante usa la stima.
    Chi chiama ha già controllato `has_budget`: qui la richiesta si conta."""
    day = today_rome(now())
    _calls[day] = _calls.get(day, 0) + 1
    _throttle()
    resp = client.get(URL, params={"fromPlace": _place(a), "toPlace": _place(b),
                                   "time": departure(now()).strftime("%Y-%m-%dT%H:%M:%SZ")},
                      headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    body = resp.json()
    itineraries = body.get("itineraries") if isinstance(body, dict) else None
    if not isinstance(itineraries, list):
        raise ValueError("risposta di Transitous senza itinerari")
    if not itineraries:
        return None
    durations = [d for d in map(_duration, itineraries) if d is not None]
    if not durations:
        raise ValueError("risposta di Transitous senza durate valide")
    return min(durations) / 60
