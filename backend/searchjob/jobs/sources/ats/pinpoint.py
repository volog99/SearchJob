"""Pinpoint: feed JSON documentato degli annunci (`<azienda>.pinpointhq.com/postings.json`)."""

from datetime import UTC, datetime
from typing import Any

import httpx

from searchjob.jobs.sources.ats.common import TIMEOUT, place
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text
from searchjob.jobs.sources.pay import annual_eur

_TEXT = ("description", "key_responsibilities", "skills_knowledge_expertise", "benefits")


def _salary(j: dict[str, Any]) -> tuple[float | None, float | None, str | None]:
    if not j.get("compensation_visible"):
        return None, None, None
    return annual_eur(j.get("compensation_minimum"), j.get("compensation_maximum"), j.get("compensation_currency"),
                      j.get("compensation_frequency"))


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    r = client.get(f"https://{tenant}.pinpointhq.com/postings.json", timeout=TIMEOUT)
    r.raise_for_status()
    now = datetime.now(UTC)
    jobs = []
    for j in r.json().get("data") or []:
        if not j.get("title"):
            continue
        low, high, unit = _salary(j)
        text = " ".join(t for t in (html_text(j.get(k)) for k in _TEXT) if t)
        loc = j.get("location") or {}
        jobs.append(RawJob(source_kind="ats", fetched_at=now, external_id=f"pinpoint:{tenant}:{j['id']}" if j.get("id") else None,
                           title=j["title"].strip(),
                           location=place(loc.get("city") or loc.get("name"), remote=j.get("workplace_type") == "remote"),
                           contract=j.get("employment_type_text") or None, description=text or None,
                           url=j.get("url"), apply_url=j.get("url"), apply_channel="form",
                           expires_at=j.get("deadline_at") or None, salary_min=low, salary_max=high, salary_unit=unit,
                           raw={"board": "pinpoint"}))
    return jobs
