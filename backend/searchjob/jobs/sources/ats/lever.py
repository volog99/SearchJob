# Adattato da career-ops/providers/lever.mjs
from datetime import UTC, datetime

import httpx

from searchjob.jobs.sources.base import RawJob, SearchQuery


def _location(categories: dict) -> str | None:  # type: ignore[type-arg]
    places = [categories.get("location") or "", *(categories.get("allLocations") or [])]
    unique = list(dict.fromkeys(p.strip() for p in places if p and p.strip()))
    return ", ".join(unique) or None


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    eu, _, slug = tenant.rpartition(":")
    r = client.get(f"https://api.{'eu.' if eu else ''}lever.co/v0/postings/{slug}", params={"mode": "json"},
                   timeout=30)
    r.raise_for_status()
    now = datetime.now(UTC)
    jobs = []
    for j in r.json():
        created = j.get("createdAt")
        categories = j.get("categories") or {}
        jobs.append(RawJob(source_kind="ats", fetched_at=now, external_id=f"lever:{slug}:{j['id']}" if j.get("id") else None,
                           title=j.get("text"), location=_location(categories),
                           contract=categories.get("commitment"), description=j.get("descriptionPlain"),
                           url=j.get("hostedUrl"), apply_url=j.get("applyUrl") or j.get("hostedUrl"),
                           apply_channel="form",
                           posted_at=datetime.fromtimestamp(created / 1000, UTC).isoformat() if created else None,
                           raw={"board": "lever"}))
    return jobs
