# Adattato da career-ops/providers/personio.mjs (feed XML documentato)
import xml.etree.ElementTree as ET
from datetime import UTC, datetime

import httpx

from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text


def _t(node: ET.Element, tag: str) -> str | None:
    return (node.findtext(tag) or "").strip() or None


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    r = client.get(f"https://{tenant}/xml", params={"language": "it"}, timeout=30)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    now = datetime.now(UTC)
    jobs: list[RawJob] = []
    for pos in root.iter("position"):
        sections = [f"{_t(d, 'name')}: {html_text(_t(d, 'value'))}" for d in pos.iter("jobDescription")]
        contract = ", ".join(c for c in (_t(pos, "employmentType"), _t(pos, "schedule")) if c) or None
        url = f"https://{tenant}/job/{_t(pos, 'id')}"
        jobs.append(RawJob(source_kind="ats", fetched_at=now, external_id=f"personio:{tenant}:{_t(pos, 'id')}" if _t(pos, "id") else None,
                           title=_t(pos, "name"), company=_t(pos, "subcompany"), location=_t(pos, "office"),
                           contract=contract, description="\n".join(sections) or None, url=url, apply_url=url,
                           apply_channel="form", posted_at=_t(pos, "createdAt"), raw={"board": "personio"}))
    return jobs
