# Adattato da career-ops/providers/workable.mjs (MIT, © 2026 Santiago Fernández de Valderrama)
"""Workable: API pubblica del widget della pagina carriere (`/api/v1/widget/accounts/<azienda>`)."""

from datetime import UTC, datetime

import httpx

from searchjob.jobs.sources.ats.common import TIMEOUT, place
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    r = client.get(f"https://apply.workable.com/api/v1/widget/accounts/{tenant}", params={"details": "true"},
                   timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()
    company = (data.get("name") or "").strip() or None
    now = datetime.now(UTC)
    jobs = []
    for j in data.get("jobs") or []:
        if not j.get("title"):
            continue
        code = j.get("shortcode")
        jobs.append(RawJob(source_kind="ats", fetched_at=now, external_id=f"workable:{tenant}:{code}" if code else None,
                           title=j["title"].strip(), company=company,
                           location=place(j.get("city"), j.get("state"), j.get("country"), remote=bool(j.get("telecommuting"))),
                           contract=j.get("employment_type") or None, description=html_text(j.get("description")),
                           url=j.get("url") or j.get("shortlink"),
                           apply_url=j.get("application_url") or j.get("url") or j.get("shortlink"),
                           apply_channel="form", posted_at=j.get("published_on") or None, raw={"board": "workable"}))
    return jobs
