"""Interfaccia comune delle fonti di annunci: annuncio grezzo, query di ricerca, adattatore."""

import re
import unicodedata
from datetime import datetime
from html import unescape
from typing import Any, Literal, Protocol

import httpx
from pydantic import BaseModel

from searchjob.jobs.models import JobPosting, Source

SourceKind = Literal["email_alert", "manual", "jsonld", "adzuna", "jooble", "ats", "recipe_page", "public_endpoint", "inpa", "gu_concorsi", "agency",
                     "arbeitnow", "remotive", "remoteok", "jobspy", "eures",
                     "jobicy", "himalayas", "weworkremotely", "hn_hiring"]


class SourcePaused(Exception):
    """La fonte va messa in pausa «da aggiornare» (ricetta non più valida): il messaggio va all'utente."""


class SourceNeedsSetup(Exception):
    """Manca una configurazione dell'utente (chiave API, account email): la fonte è «da configurare»,
    non in errore. Va sollevata prima di qualunque chiamata di rete; il messaggio dice dove completarla."""


class SourceDeferred(Exception):
    """La fonte si legge al giro dopo (es. tetto di pagine con il modello locale): nessun errore, e la data della
    visita (`last_run_at`) resta indietro, così nessun annuncio va perso."""


class RawJob(JobPosting):
    """Annuncio come arriva dalla fonte. `raw` contiene solo metadati, mai il corpo di un'email."""
    source_kind: str
    external_id: str | None = None
    fetched_at: datetime
    salary_text: str | None = None
    raw: dict[str, Any] = {}


def mark_read_with(jobs: list[RawJob], how: str) -> list[RawJob]:
    """«Letto con» (pagina, browser, json, documento) sugli annunci che non lo dicono ancora."""
    for job in jobs:
        job.read_with = job.read_with or how
    return jobs


class SearchQuery(BaseModel):
    roles: list[str] = []
    zone: str | None = None
    radius_km: int | None = None
    keywords: list[str] = []
    max_days_old: int | None = None  # «pubblicati negli ultimi N giorni»: lo usano le fonti che lo sanno chiedere (F14)


class SourceAdapter(Protocol):
    kind: str

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]: ...


def html_text(value: str | None) -> str | None:
    """Testo pulito da un frammento HTML: niente tag, entità decodificate, spazi compattati."""
    if not value:
        return None
    text = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", str(value))).replace("\xa0", " ")).strip()
    return re.sub(r"\s+([.,;:!?…])", r"\1", text) or None


def search_terms(query: SearchQuery, limit: int = 5) -> list[str]:
    """Una ricerca per ruolo; senza ruoli né parole chiave una sola ricerca ampia."""
    if query.roles:
        return query.roles[:limit]
    return [" ".join(query.keywords)]


STEM = 5


def _fold(text: str | None) -> str:
    folded = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(c for c in folded if not unicodedata.combining(c))


def _stems(text: str | None) -> set[str]:
    words = re.findall(r"[a-z0-9]+", _fold(text))
    return {w[:STEM] for w in words if len(w) >= 4}


def matches_roles(title: str | None, roles: list[str]) -> bool:
    """Filtro locale sul titolo: senza ruoli passa tutto; altrimenti serve una parola in comune."""
    if not roles:
        return True
    title_stems = _stems(title)
    title_words = set(re.findall(r"[a-z0-9]+", _fold(title)))
    for role in roles:
        stems = _stems(role)
        if stems & title_stems:
            return True
        if not stems and set(re.findall(r"[a-z0-9]+", _fold(role))) & title_words:  # sigle corte: OSS, ASA, Dev
            return True
    return False


def expand_roles(roles: list[str]) -> list[str]:
    """Ruoli più i sinonimi ESCO (se l'indice è installato)."""
    from searchjob.jobs.esco import (
        synonyms,  # import ritardato: esco non dipende dalle fonti
    )

    return list(dict.fromkeys([*roles, *(s for r in roles for s in synonyms(r))]))
