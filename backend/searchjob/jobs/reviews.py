"""Raccolta delle recensioni di un sito di annunci (spec Fonti intelligenti §5.1), senza AI.

Ricerca web («recensioni», «opinioni», «truffa») ed eventualmente Reddit; Trustpilot e Google Recensioni
non si leggono (termini d'uso). Si deduplicano i testi simili e si tengono le ultime 50 per dominio."""

from collections.abc import Callable
from difflib import SequenceMatcher

import httpx
from pydantic import BaseModel

from searchjob.jobs import websearch
from searchjob.jobs.webpolicy import host

KEEP = 50
QUERIES = ("{d} recensioni", "{d} opinioni", "{d} truffa")
EXCLUDED = ("trustpilot.", "google.", "paginegialle.it")
SIMILAR = 0.9


class Review(BaseModel):
    domain: str
    origin_site: str
    url: str
    excerpt: str
    published_at: str | None = None
    tone: str | None = None


def similar(a: str, b: str) -> bool:
    """Testi uguali o quasi (somiglianza ≥ 0,9); la usa anche l'indagine online per togliere le prove doppie."""
    return a == b or SequenceMatcher(None, a, b).ratio() >= SIMILAR


def collect_reviews(domain: str, *, search: websearch.SearchBackend | None = None,
                    reddit: Callable[[str], list[Review]] | None = None) -> list[Review]:
    search = search or websearch.get_backend()
    found: list[Review] = []
    for query in QUERIES:
        for r in search.search(query.format(d=domain), max_results=20):
            site = host(r.url)
            text = " ".join(x for x in (r.title, r.snippet) if x).strip()
            if not text or any(site.startswith(e) or f".{e}" in f".{site}" for e in EXCLUDED) or site == domain:
                continue
            found.append(Review(domain=domain, origin_site=site, url=r.url, excerpt=text[:600]))
    if reddit is not None:
        try:
            found += reddit(domain)
        except (httpx.HTTPError, KeyError, ValueError):
            pass  # fonte di recensioni non disponibile: si continua con le altre
    unique: list[Review] = []
    for review in sorted(found, key=lambda r: r.published_at or "", reverse=True):
        key = review.excerpt.lower()
        if not any(similar(key, u.excerpt.lower()) for u in unique):
            unique.append(review)
        if len(unique) >= KEEP:
            break
    return unique
