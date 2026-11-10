# Adattato da JobRadar/jobradar/sources/aggregators.py (JoobleSource)
"""API Jooble. Chiave nella cassaforte: `api:jooble`."""

from datetime import UTC, datetime
from typing import Any

import httpx

from searchjob.core import keys
from searchjob.core.errors import friendly
from searchjob.jobs.models import Source
from searchjob.jobs.sources.base import (
    RawJob,
    SearchQuery,
    SourceNeedsSetup,
    html_text,
    search_terms,
)


def _job(item: dict[str, Any], now: datetime) -> RawJob:
    return RawJob(source_kind="jooble", fetched_at=now, external_id=f"jooble:{item['id']}" if item.get("id") else None,
                  title=html_text(item.get("title")), company=item.get("company") or None,
                  location=item.get("location") or None, url=item.get("link"),
                  description=html_text(item.get("snippet")), salary_text=item.get("salary") or None,
                  contract=item.get("type") or None, posted_at=item.get("updated"),
                  raw={"board": item.get("source") or "jooble"})


class JoobleAdapter:
    kind = "jooble"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        found = keys.get_key("jooble")
        key = found["api_key"] if found else None
        if not key:
            raise SourceNeedsSetup("Jooble: inserisci la chiave API gratuita in Impostazioni → Chiavi API")
        now = datetime.now(UTC)
        jobs: list[RawJob] = []
        for term in search_terms(query):
            body = {"keywords": term, "location": query.zone or "", "page": "1"}
            if query.radius_km:
                body["radius"] = str(query.radius_km)
            try:
                keys.record_use(found["_id"] if found else None)
                response = client.post(f"https://jooble.org/api/{key}", json=body, timeout=30)
                response.raise_for_status()
            except httpx.HTTPError as exc:
                raise RuntimeError(f"Jooble non risponde: {friendly(exc)}") from None
            jobs.extend(_job(item, now) for item in response.json().get("jobs", []))
        return jobs
