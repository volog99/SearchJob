"""Google Places (spec §5 «Clienti»): **solo** con l'API Places della chiave dell'utente, mai la pagina di Google.
Una richiesta Text Search per soggetto (nome e città dell'azienda o dell'agenzia, mai una persona) con voto medio,
numero di recensioni e fino a 5 recensioni; conta sulla quota mensile condivisa con le candidature spontanee
(`places_usage` e `places_monthly_cap` nelle impostazioni, come `companies/finders/places.py`).
Senza chiave, o con la quota finita: `saltata` con il link alla ricerca su Google Maps.
Nota di costo: il campo `reviews` fa scattare lo SKU «Enterprise + Atmosphere» (soglia gratuita più bassa della
ricerca semplice); il numero esatto si controlla nella console di Google prima della prova reale (N4)."""

import threading
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any, Protocol
from urllib.parse import quote_plus

import httpx
from sqlmodel import Session

from searchjob.core import keys
from searchjob.inquiry.collectors.common import (
    clean,
    each,
    evidence,
    query_name,
    request_timeout,
    wants_company,
)
from searchjob.inquiry.policy import blocked
from searchjob.inquiry.types import CollectContext, Evidence, SourceStatus, Subject
from searchjob.settings.service import get_settings, update_settings

SITE = "maps.google.com"
API = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = ("places.displayName,places.formattedAddress,places.rating,places.userRatingCount,places.reviews,"
              "places.googleMapsUri")
MAX_REVIEWS = 5


class Quota(Protocol):
    def take(self, key_id: str | None) -> bool: ...


class SettingsQuota:
    """Quota mensile di Places nelle impostazioni: una richiesta si conta prima di partire, come le altre letture
    di Places; quota finita = nessuna richiesta. Il lucchetto rende lettura e scrittura un passo solo: azienda e
    agenzia in parallelo non leggono lo stesso conteggio."""

    _lock = threading.Lock()

    def take(self, key_id: str | None) -> bool:
        from searchjob.core import db

        month = datetime.now(UTC).strftime("%Y-%m")
        with self._lock, Session(db.engine) as session:
            cfg = get_settings(session)
            usage = cfg.places_usage or {}
            used = int(usage.get("richieste", 0)) if usage.get("mese") == month else 0
            if used >= cfg.places_monthly_cap:
                return False
            update_settings(session, {"places_usage": {"mese": month, "richieste": used + 1}}, log=False)
        keys.record_use(key_id, 1)
        return True


def saved_key() -> dict[str, str] | None:
    """Chiave Google Places della cassaforte; cassaforte bloccata o assente = nessuna (la fonte è `saltata`)."""
    try:
        return keys.get_key("google_places")
    except Exception:  # noqa: BLE001 - cassaforte bloccata o database occupato: Places si salta, il resto prosegue
        return None


def maps_link(subject: Subject) -> str:
    words = " ".join(w for w in (query_name(subject.name), subject.city or "") if w)
    return f"https://www.google.com/maps/search/?api=1&query={quote_plus(words)}"


def _italian(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


def _review(item: dict[str, Any], fallback_url: str) -> Evidence | None:
    """Una recensione: testo, voto e data; mai il nome di chi l'ha scritta (`authorAttribution` resta fuori)."""
    text = item.get("text") or item.get("originalText") or {}
    body = text.get("text") if isinstance(text, dict) else None
    url = str(item.get("googleMapsUri") or "")
    if not body or not url.startswith("https://") or url == fallback_url:
        return None
    ev = evidence("clienti", url, "Recensione su Google Maps", body, site=SITE, published_at=_day(item.get("publishTime")))
    rating = item.get("rating")
    return ev.model_copy(update={"rating": float(rating)}) if ev is not None and isinstance(rating, (int, float)) else ev


def _place(place: dict[str, Any], name: str) -> list[Evidence]:
    url = str(place.get("googleMapsUri") or "")
    shown = (place.get("displayName") or {}).get("text") or name
    rating, count = place.get("rating"), place.get("userRatingCount")
    reviews = [r for r in (place.get("reviews") or [])[:MAX_REVIEWS] if isinstance(r, dict)]
    own = each(reviews, lambda r: _review(r, url))
    parts = []
    if isinstance(rating, (int, float)):
        parts.append(f"Voto medio {_italian(float(rating))} su 5" + (f" ({count} recensioni)." if count else "."))
    if place.get("formattedAddress"):
        parts.append(f"Indirizzo: {place['formattedAddress']}.")
    linked = {e.excerpt for e in own}
    for item in reviews:  # recensioni senza un link proprio: le prime 3 citate nella scheda
        text = item.get("text")
        body = str(text.get("text") or "") if isinstance(text, dict) else ""
        quote = clean(body, 140)
        if quote and clean(body) not in linked and sum(p.startswith("«") for p in parts) < 3:
            parts.append(f"«{quote}»")
    found: list[Evidence] = []
    if url.startswith("https://") and parts:
        head = evidence("clienti", url, f"{shown} su Google Maps", " ".join(parts), site=SITE)
        if head is not None:
            found.append(head.model_copy(update={"rating": float(rating)}) if isinstance(rating, (int, float)) else head)
    return found + own


class PlacesCollector:
    name = "google-places"

    def __init__(self, key: Callable[[], dict[str, str] | None] = saved_key, quota: Quota | None = None) -> None:
        self._key, self._quota = key, quota or SettingsQuota()

    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]:
        name = query_name(subject.name)
        if not wants_company(subject):  # mai il nome di una persona a Google
            return [], []
        link = maps_link(subject)
        try:
            found = self._key()
            if not found or not found.get("api_key"):
                return [], [SourceStatus(site=SITE, status="saltata", url=link,
                                         detail="serve la chiave di Google Places: apri il link")]
            if API in ctx.blocked:
                return [], [SourceStatus(site=SITE, status="bloccata", url=link, detail=ctx.blocked.reason(API))]
            if ctx.expired():
                return [], [SourceStatus(site=SITE, status="saltata", url=link, detail="tempo finito")]
            return self._ask(ctx, found, f"{name} {subject.city or ''}".strip(), name, link)
        except Exception:  # noqa: BLE001 - contratto: mai eccezioni fuori dal raccoglitore
            return [], [SourceStatus(site=SITE, status="errore", url=link, detail="lettura non riuscita")]

    def _ask(self, ctx: CollectContext, key: dict[str, str], query: str, name: str,
             link: str) -> tuple[list[Evidence], list[SourceStatus]]:
        try:
            with ctx.limiter.slot(API, ctx.deadline) as ok:
                if not ok:
                    return [], [SourceStatus(site=SITE, status="saltata", url=link, detail="tempo finito")]
                if not self._quota.take(key.get("_id")):  # dentro lo slot: una richiesta che non parte non conta
                    return [], [SourceStatus(site=SITE, status="saltata", url=link,
                                             detail="quota mensile di Google Places finita: apri il link")]
                response = ctx.client.post(API, json={"textQuery": query, "languageCode": "it", "pageSize": 1},
                                           headers={"X-Goog-Api-Key": key["api_key"], "X-Goog-FieldMask": FIELD_MASK},
                                           timeout=request_timeout(ctx))
        except httpx.HTTPError:
            return [], [SourceStatus(site=SITE, status="errore", url=link, detail="servizio non raggiungibile")]
        if response.status_code in (400, 401, 403):  # chiave sbagliata o API non attiva: non è un blocco del sito
            return [], [SourceStatus(site=SITE, status="errore", url=link,
                                     detail="Google rifiuta la chiave di Places: controllala in Impostazioni")]
        hit, why = blocked(response.status_code, response.text, response.headers)
        if hit:
            ctx.blocked.add(API, why)
            return [], [SourceStatus(site=SITE, status="bloccata", url=link, detail=why)]
        if response.status_code >= 400:
            return [], [SourceStatus(site=SITE, status="errore", url=link,
                                     detail=f"il servizio non risponde (HTTP {response.status_code})")]
        places = (response.json() or {}).get("places") or []
        found = _place(places[0], name) if places and isinstance(places[0], dict) else []
        return found, [SourceStatus(site=SITE, status="letta" if found else "vuota", url=link)]
