"""Tempi con i mezzi pubblici da Transitous (MOTIS 2, `GET /api/v6/plan`; piano fonti-mappa F1).

Regole d'uso (transitous.org/api, lette il 05/12/2026): progetto open source e non commerciale, `User-Agent` con
nome, versione e contatto, link visibile a transitous.org/sources con l'attribuzione OSM, oltre 720 `/plan` in 24 ore
va concordato, mai il server di staging. Quindi: solo i centroidi dei comuni arrotondati a 3 decimali (mai indirizzi
o dati del profilo), 1 richiesta al secondo, al massimo `DAILY_CAP` nelle ultime 24 ore, una sola coppia alla volta (mai in
blocco). La risposta è un dato non fidato: vale solo una durata numerica plausibile.
"""

import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from importlib import metadata
from typing import Any

import httpx

from searchjob.core.clock import ROME

URL = "https://api.transitous.org/api/v6/plan"
SOURCES_URL = "https://transitous.org/sources/"
ATTRIBUTION = "© OpenStreetMap contributors · orari dei mezzi Transitous"
MIN_GAP_S = 1.0
DAILY_CAP = 500  # nelle ultime 24 ore: sotto le 720 oltre le quali Transitous chiede di accordarsi
WINDOW = timedelta(hours=24)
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
_gap_lock = threading.Lock()  # 1 richiesta al secondo anche con più richieste HTTP in parallelo
_cap_lock = threading.Lock()  # controllo e presa del posto nel tetto in un solo passo
_calls: deque[datetime] = deque()  # istanti delle richieste nelle ultime 24 ore, dal più vecchio
_seeded = False  # al primo uso il conteggio parte dai tempi salvati nelle ultime 24 ore (riavvio)
no_link: set[tuple[str, str]] = set()  # coppie di comuni senza collegamento: non si richiedono fino al riavvio


def reset() -> None:
    """Svuota lo stato in memoria (test)."""
    global _last_request, _seeded
    _last_request = 0.0
    _seeded = False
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


def window_start() -> datetime:
    """Inizio delle ultime 24 ore: il tetto di Transitous è per 24 ore, non per giorno di calendario."""
    return now() - WINDOW


def _count(saved: Callable[[], list[datetime]]) -> int:
    """Richieste nelle ultime 24 ore (da chiamare con `_cap_lock` preso)."""
    global _seeded
    if not _seeded:
        _seeded = True
        _calls.extend(sorted(s if s.tzinfo else s.replace(tzinfo=UTC) for s in saved()))  # SQLite: senza fuso
    start = window_start()
    while _calls and _calls[0] <= start:
        _calls.popleft()
    return len(_calls)


def has_budget(saved: Callable[[], list[datetime]]) -> bool:
    """C'è ancora posto nel tetto delle ultime 24 ore (senza prenderlo). `saved`: istanti dei tempi salvati."""
    with _cap_lock:
        return _count(saved) < DAILY_CAP


def take_slot(saved: Callable[[], list[datetime]]) -> bool:
    """Prende un posto nel tetto; False se è pieno (nessuna richiesta)."""
    with _cap_lock:
        if _count(saved) >= DAILY_CAP:
            return False
        _calls.append(now())
        return True


def _throttle() -> None:
    global _last_request
    with _gap_lock:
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
    Chi chiama ha già preso il posto con `take_slot`."""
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
