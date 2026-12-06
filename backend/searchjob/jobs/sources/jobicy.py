"""Jobicy (API pubblica senza chiave, endpoint unico `/api/jobs`): lavoro da remoto aperto all'Italia (`geo=italy`).
Termini d'uso: citare Jobicy con il link all'annuncio, candidature sul link originale e al più una lettura
automatica l'ora; per questo l'ora dell'ultima lettura resta nella config e una nuova lettura prima di un'ora
non fa richieste."""

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from searchjob.core.errors import friendly
from searchjob.jobs.models import Source
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text
from searchjob.jobs.sources.discards import screen
from searchjob.jobs.sources.pay import annual_eur
from searchjob.jobs.sources.remote_common import (
    MAX_PER_SOURCE,
)

API = "https://jobicy.com/api/jobs"
MIN_GAP = timedelta(hours=1)


def _recent(source: Source, now: datetime) -> bool:
    try:
        last = datetime.fromisoformat(str(source.config.get("ultima_lettura") or ""))
    except ValueError:
        return False
    return now - (last if last.tzinfo else last.replace(tzinfo=UTC)) < MIN_GAP


def _job(item: dict[str, Any], now: datetime) -> RawJob:
    low, high, unit = annual_eur(item.get("salaryMin"), item.get("salaryMax"), item.get("salaryCurrency"),
                                 item.get("salaryPeriod"))
    kinds = item.get("jobType") or []
    return RawJob(source_kind="jobicy", fetched_at=now, external_id=f"jobicy:{item['id']}",
                  title=html_text(item.get("jobTitle")), company=item.get("companyName") or None,
                  location=item.get("jobGeo") or None, url=item.get("url"), apply_url=item.get("url"),
                  contract=", ".join(kinds) if isinstance(kinds, list) and kinds else None,
                  description=html_text(item.get("jobDescription") or item.get("jobExcerpt")),
                  posted_at=item.get("pubDate"), expires_at=item.get("expiryDate"),
                  salary_min=low, salary_max=high, salary_unit=unit,
                  raw={"board": "jobicy", "attribution": "via Jobicy"})


class JobicyAdapter:
    kind = "jobicy"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        now = datetime.now(UTC)
        if _recent(source, now):
            return []  # termini di Jobicy: non più di una lettura l'ora
        try:
            jsonld.limiter.wait(API)
            response = client.get(API, params={"geo": "italy", "count": 100}, timeout=30)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Jobicy non risponde: {friendly(exc)}") from None
        source.config = {**source.config, "ultima_lettura": now.isoformat()}
        items = [i for i in response.json().get("jobs") or [] if i.get("id") and i.get("jobTitle")]
        keep = screen(items, query, title=lambda i: i.get("jobTitle"), location=lambda i: i.get("jobGeo"),
                      description=lambda i: i.get("jobDescription"), remote=lambda _i: True, key=lambda i: i.get("id"))
        return [_job(i, now) for i in keep[:MAX_PER_SOURCE]]
