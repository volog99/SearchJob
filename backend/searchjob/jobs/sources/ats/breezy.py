"""Breezy HR: elenco pubblico in JSON della pagina carriere (`<azienda>.breezy.hr/json`).
Lo stipendio è un testo libero: si legge solo se è in euro, altrimenti resta nei metadati."""

from datetime import UTC, datetime
from typing import Any

import httpx

from searchjob.jobs.sources.ats.common import TIMEOUT, place
from searchjob.jobs.sources.base import RawJob, SearchQuery
from searchjob.jobs.sources.pay import euro_text


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    r = client.get(f"https://{tenant}.breezy.hr/json", timeout=TIMEOUT)
    r.raise_for_status()
    now = datetime.now(UTC)
    jobs = []
    for j in r.json() or []:
        if not j.get("name"):
            continue
        loc = j.get("location") or {}
        salary = (j.get("salary") or "").strip()
        raw: dict[str, Any] = {"board": "breezy"}
        if salary and not euro_text(salary):
            raw["stipendio"] = salary
        jobs.append(RawJob(source_kind="ats", fetched_at=now, external_id=f"breezy:{tenant}:{j['id']}" if j.get("id") else None,
                           title=j["name"].strip(), company=(j.get("company") or {}).get("name") or None,
                           location=place(loc.get("name"), remote=bool(loc.get("is_remote"))),
                           contract=(j.get("type") or {}).get("name") or None, url=j.get("url"), apply_url=j.get("url"),
                           apply_channel="form", posted_at=j.get("published_date") or None,
                           salary_text=euro_text(salary), raw=raw))
    return jobs
