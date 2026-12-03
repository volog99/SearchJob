# Adattato da career-ops/providers/ashby.mjs (MIT, © 2026 Santiago Fernández de Valderrama)
"""Ashby: API pubblica della bacheca (`posting-api`), con lo stipendio quando l'azienda lo pubblica."""

from datetime import UTC, datetime
from typing import Any

import httpx

from searchjob.jobs.sources.ats.common import TIMEOUT, place
from searchjob.jobs.sources.base import RawJob, SearchQuery
from searchjob.jobs.sources.pay import annual_eur


def _salary(compensation: dict[str, Any] | None) -> tuple[float | None, float | None, str | None, str | None]:
    """(min, max, unità, testo): numeri solo in euro all'anno; per le altre valute resta il riassunto."""
    for tier in (compensation or {}).get("compensationTiers") or []:
        for part in tier.get("components") or []:
            if part.get("compensationType") == "Salary":
                low, high, unit = annual_eur(part.get("minValue"), part.get("maxValue"), part.get("currencyCode"),
                                             part.get("interval"))
                return low, high, unit, None if unit else part.get("summary")
    return None, None, None, None


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    r = client.get(f"https://api.ashbyhq.com/posting-api/job-board/{tenant}",
                   params={"includeCompensation": "true"}, timeout=TIMEOUT)
    r.raise_for_status()
    now = datetime.now(UTC)
    jobs = []
    for j in r.json().get("jobs") or []:
        if j.get("isListed") is False or not j.get("title"):
            continue
        low, high, unit, text = _salary(j.get("compensation"))
        others = [s.get("location") for s in j.get("secondaryLocations") or [] if isinstance(s, dict)]
        raw: dict[str, Any] = {"board": "ashby"}
        if text:
            raw["stipendio"] = text
        jobs.append(RawJob(source_kind="ats", fetched_at=now, external_id=f"ashby:{tenant}:{j['id']}" if j.get("id") else None,
                           title=j["title"].strip(), location=place(j.get("location"), *others, remote=bool(j.get("isRemote"))),
                           contract=j.get("employmentType") or None, description=j.get("descriptionPlain") or None,
                           url=j.get("jobUrl"), apply_url=j.get("applyUrl") or j.get("jobUrl"), apply_channel="form",
                           posted_at=j.get("publishedAt"), salary_min=low, salary_max=high, salary_unit=unit, raw=raw))
    return jobs
