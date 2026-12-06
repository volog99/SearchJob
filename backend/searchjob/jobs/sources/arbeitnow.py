"""Arbeitnow (API pubblica senza chiave): annunci europei, si tengono solo quelli da remoto in inglese o italiano.
Link sempre alla pagina di Arbeitnow, come chiedono i suoi termini."""

from datetime import UTC, datetime
from typing import Any

import httpx

from searchjob.core.errors import friendly
from searchjob.jobs.models import Source
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text
from searchjob.jobs.sources.discards import screen
from searchjob.jobs.sources.remote_common import (
    MAX_PER_SOURCE,
    iso_from_epoch,
)

API = "https://www.arbeitnow.com/api/job-board-api"


def _job(item: dict[str, Any], now: datetime) -> RawJob:
    return RawJob(source_kind="arbeitnow", fetched_at=now, external_id=f"arbeitnow:{item['slug']}",
                  title=html_text(item.get("title")), company=item.get("company_name") or None,
                  location=item.get("location") or None, url=item.get("url"),
                  description=html_text(item.get("description")), posted_at=iso_from_epoch(item.get("created_at")),
                  raw={"board": "arbeitnow", "attribution": "via Arbeitnow"})


class ArbeitnowAdapter:
    kind = "arbeitnow"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        try:
            jsonld.limiter.wait(API)
            response = client.get(API, timeout=30)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Arbeitnow non risponde: {friendly(exc)}") from None
        now = datetime.now(UTC)
        items = [i for i in response.json().get("data", []) if i.get("slug")]
        keep = screen(items, query, title=lambda i: i.get("title"), location=lambda i: i.get("location"),
                      description=lambda i: i.get("description"), remote=lambda i: bool(i.get("remote")), key=lambda i: i.get("slug"))
        return [_job(i, now) for i in keep[:MAX_PER_SOURCE]]
