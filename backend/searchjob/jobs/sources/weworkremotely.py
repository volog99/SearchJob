"""We Work Remotely (feed RSS pubblico, pagina ufficiale dei feed): lavoro da remoto; si tengono gli annunci
aperti al mondo o all'Europa (campo `region`). Il titolo è «Azienda: Ruolo». Link sempre a We Work Remotely."""

import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import httpx

from searchjob.core.errors import friendly
from searchjob.jobs.models import Source
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text
from searchjob.jobs.sources.discards import screen
from searchjob.jobs.sources.remote_common import (
    MAX_PER_SOURCE,
)

FEED = "https://weworkremotely.com/remote-jobs.rss"


def _t(node: ET.Element, tag: str) -> str | None:
    return (node.findtext(tag) or "").strip() or None


def _date(value: str | None) -> str | None:
    try:
        return parsedate_to_datetime(value or "").isoformat()
    except (TypeError, ValueError):
        return None


def _job(item: ET.Element, now: datetime) -> RawJob:
    company, sep, role = (_t(item, "title") or "").partition(": ")
    link = _t(item, "link") or _t(item, "guid")
    return RawJob(source_kind="weworkremotely", fetched_at=now, external_id=f"weworkremotely:{_t(item, 'guid') or link}",
                  title=(role if sep else company).strip(), company=company.strip() if sep else None,
                  location=_t(item, "region"), contract=_t(item, "type"), url=link, apply_url=link,
                  description=html_text(_t(item, "description")), posted_at=_date(_t(item, "pubDate")),
                  expires_at=_date(_t(item, "expires_at")),
                  raw={"board": "weworkremotely", "attribution": "via We Work Remotely"})


class WeWorkRemotelyAdapter:
    kind = "weworkremotely"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        now = datetime.now(UTC)
        try:
            jsonld.limiter.wait(FEED)
            response = client.get(FEED, timeout=30)
            response.raise_for_status()
            root = ET.fromstring(response.content)
        except httpx.HTTPError as exc:
            raise RuntimeError(f"We Work Remotely non risponde: {friendly(exc)}") from None
        except ET.ParseError:
            raise RuntimeError("We Work Remotely: il feed non si legge") from None
        jobs = [_job(item, now) for item in root.iter("item") if _t(item, "title")]
        keep = screen([j for j in jobs if (j.title or "").strip()], query, title=lambda j: j.title,
                      location=lambda j: j.location, description=lambda j: j.description, key=lambda j: j.external_id)
        return keep[:MAX_PER_SOURCE]
