# Adattato da career-ops/providers/teamtailor.mjs (MIT, © 2026 Santiago Fernández de Valderrama)
"""Teamtailor: feed RSS pubblico `jobs.rss` della pagina carriere."""

import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

from searchjob.jobs.sources.ats.common import TIMEOUT, place
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text

TT = "{https://teamtailor.com/locations}"


def _t(node: ET.Element, tag: str) -> str | None:
    return (node.findtext(tag) or "").strip() or None


def _date(value: str | None) -> str | None:
    try:
        return parsedate_to_datetime(value or "").isoformat()
    except (TypeError, ValueError):
        return None


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    r = client.get(f"https://{tenant}.teamtailor.com/jobs.rss", timeout=TIMEOUT)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    now = datetime.now(UTC)
    jobs = []
    for item in root.iter("item"):
        title = _t(item, "title")
        if not title:
            continue
        places = [place(_t(loc, f"{TT}city") or _t(loc, f"{TT}name"), _t(loc, f"{TT}country"))
                  for loc in item.iter(f"{TT}location")]
        remote = (_t(item, "remoteStatus") or "") in ("fully", "temporary")
        guid = _t(item, "guid")
        jobs.append(RawJob(source_kind="ats", fetched_at=now, external_id=f"teamtailor:{tenant}:{guid}" if guid else None,
                           title=title, location=place(*places, remote=remote),
                           description=html_text(_t(item, "description")), url=_t(item, "link"),
                           apply_url=_t(item, "link"), apply_channel="form", posted_at=_date(_t(item, "pubDate")),
                           raw={"board": "teamtailor"}))
    return jobs
