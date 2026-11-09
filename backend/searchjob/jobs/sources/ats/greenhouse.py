# Adattato da career-ops/providers/greenhouse.mjs
from datetime import UTC, datetime
from html import unescape

import httpx

from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    r = client.get(f"https://boards-api.greenhouse.io/v1/boards/{tenant}/jobs", params={"content": "true"},
                   timeout=30)
    r.raise_for_status()
    now = datetime.now(UTC)
    return [RawJob(source_kind="ats", fetched_at=now, external_id=f"greenhouse:{tenant}:{j['id']}" if j.get("id") else None,
                   title=j.get("title"), location=(j.get("location") or {}).get("name") or None,
                   description=html_text(unescape(j.get("content") or "")), url=j["absolute_url"],
                   apply_url=j["absolute_url"], apply_channel="form", posted_at=j.get("first_published"),
                   raw={"board": "greenhouse"})
            for j in r.json().get("jobs", []) if j.get("absolute_url")]
