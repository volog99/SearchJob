"""Remotive (API pubblica senza chiave): lavoro da remoto; si tengono gli annunci aperti all'Italia o all'Europa.
Lo stipendio è un testo libero: resta testo, mai un numero stimato. Link sempre a Remotive."""

from datetime import UTC, datetime
from typing import Any

import httpx

from searchjob.core.errors import friendly
from searchjob.jobs.models import Source
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text, search_terms
from searchjob.jobs.sources.discards import screen
from searchjob.jobs.sources.remote_common import (
    MAX_PER_SOURCE,
)

API = "https://remotive.com/api/remote-jobs"


def _job(item: dict[str, Any], now: datetime) -> RawJob:
    return RawJob(source_kind="remotive", fetched_at=now, external_id=f"remotive:{item['id']}",
                  title=html_text(item.get("title")), company=item.get("company_name") or None,
                  location=item.get("candidate_required_location") or None, url=item.get("url"),
                  description=html_text(item.get("description")), salary_text=item.get("salary") or None,
                  posted_at=item.get("publication_date"),
                  raw={"board": "remotive", "attribution": "via Remotive"})


class RemotiveAdapter:
    kind = "remotive"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        now = datetime.now(UTC)
        items: dict[str, dict[str, Any]] = {}
        for term in (search_terms(query) if query.roles or query.keywords else [""]):
            try:
                jsonld.limiter.wait(API)
                response = client.get(API, params={"search": term, "limit": 50} if term else {"limit": 50}, timeout=30)
                response.raise_for_status()
            except httpx.HTTPError as exc:
                raise RuntimeError(f"Remotive non risponde: {friendly(exc)}") from None
            items.update({str(i["id"]): i for i in response.json().get("jobs", []) if i.get("id")})
        keep = screen(items.values(), query, title=lambda i: i.get("title"),
                      location=lambda i: i.get("candidate_required_location"),
                      description=lambda i: i.get("description"), key=lambda i: i.get("id"))
        return [_job(i, now) for i in keep[:MAX_PER_SOURCE]]
