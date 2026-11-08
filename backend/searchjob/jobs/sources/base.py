"""Interfaccia comune delle fonti di annunci: annuncio grezzo, query di ricerca, adattatore."""

import re
from datetime import datetime
from html import unescape
from typing import Any, Literal, Protocol

import httpx
from pydantic import BaseModel

from searchjob.jobs.models import JobPosting, Source

SourceKind = Literal["email_alert", "manual", "jsonld", "adzuna", "jooble", "ats"]


class RawJob(JobPosting):
    """Annuncio come arriva dalla fonte. `raw` contiene solo metadati, mai il corpo di un'email."""
    source_kind: str
    external_id: str | None = None
    fetched_at: datetime
    salary_text: str | None = None
    raw: dict[str, Any] = {}


class SearchQuery(BaseModel):
    roles: list[str] = []
    zone: str | None = None
    radius_km: int | None = None
    keywords: list[str] = []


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
