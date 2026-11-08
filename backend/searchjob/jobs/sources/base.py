"""Interfaccia comune delle fonti di annunci: annuncio grezzo, query di ricerca, adattatore."""

from datetime import datetime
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
