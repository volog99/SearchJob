"""Himalayas (API pubblica senza chiave `/jobs/api/search`): lavoro da remoto aperto a chi vive in Italia
(`country=IT`). Termini: link di candidatura `applicationLink` invariato, citazione visibile di Himalayas, niente
annunci scaduti. Solo la prima pagina: robots.txt vieta di sfogliare le pagine dei risultati (`page=`)."""

from datetime import UTC, datetime
from typing import Any

import httpx

from searchjob.core.errors import friendly
from searchjob.jobs.models import Source
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text, search_terms
from searchjob.jobs.sources.discards import screen
from searchjob.jobs.sources.pay import annual_eur
from searchjob.jobs.sources.remote_common import (
    MAX_PER_SOURCE,
    iso_from_epoch,
)

API = "https://himalayas.app/jobs/api/search"


def _expired(item: dict[str, Any], now: datetime) -> bool:
    try:
        return int(str(item.get("expiryDate"))) < now.timestamp()
    except (TypeError, ValueError):
        return False


def _job(item: dict[str, Any], now: datetime) -> RawJob:
    low, high, unit = annual_eur(item.get("minSalary"), item.get("maxSalary"), item.get("currency"),
                                 item.get("salaryPeriod"))
    places = ", ".join(str(p) for p in item.get("locationRestrictions") or [] if p)
    link = item.get("applicationLink") or item.get("guid")
    return RawJob(source_kind="himalayas", fetched_at=now, external_id=f"himalayas:{item.get('guid') or link}",
                  title=html_text(item.get("title")), company=item.get("companyName") or None,
                  location=places or "Da remoto", url=link, apply_url=link,
                  contract=item.get("employmentType") or None,
                  description=html_text(item.get("description") or item.get("excerpt")),
                  posted_at=iso_from_epoch(item.get("pubDate")), expires_at=iso_from_epoch(item.get("expiryDate")),
                  salary_min=low, salary_max=high, salary_unit=unit,
                  raw={"board": "himalayas", "attribution": "via Himalayas"})


class HimalayasAdapter:
    kind = "himalayas"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        now = datetime.now(UTC)
        items: dict[str, dict[str, Any]] = {}
        for term in (search_terms(query, limit=3) if query.roles or query.keywords else [""]):
            params = {"country": "IT", "sort": "recent", **({"q": term} if term else {})}
            try:
                jsonld.limiter.wait(API)
                response = client.get(API, params=params, timeout=30)
                response.raise_for_status()
            except httpx.HTTPError as exc:
                raise RuntimeError(f"Himalayas non risponde: {friendly(exc)}") from None
            for item in response.json().get("jobs") or []:
                key = item.get("guid") or item.get("applicationLink")
                if key and item.get("title"):
                    items.setdefault(key, item)
        keep = screen([i for i in items.values() if not _expired(i, now)], query, title=lambda i: i.get("title"),
                      location=lambda i: ", ".join(str(p) for p in i.get("locationRestrictions") or []),
                      description=lambda i: i.get("description"), remote=lambda _i: True,
                      offsets=lambda i: i.get("timezoneRestrictions"), key=lambda i: i.get("guid") or i.get("applicationLink"))
        return [_job(i, now) for i in keep[:MAX_PER_SOURCE]]
