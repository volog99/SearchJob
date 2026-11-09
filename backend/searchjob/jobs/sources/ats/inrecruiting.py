# Adattato da career-ops/providers/inrecruiting.mjs (solo la prima pagina, 15 annunci)
import re
from datetime import UTC, datetime

import httpx

from searchjob.jobs.manual import fetch_page
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text

CARD = re.compile(r'<a[^>]+href=["\'](https://[a-z0-9-]+\.intervieweb\.it/jobs/[^"\'#?]+)["\'][^>]*>\s*'
                  r'<h3[^>]*>([\s\S]*?)</h3>', re.I)
LOCATION = re.compile(r'mi-location_on[\s\S]*?</i>\s*(?:<span[^>]*sr-only[^>]*>[\s\S]*?</span>)?([\s\S]*?)</span>',
                      re.I)


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    url = f"https://{tenant}.intervieweb.it/it/career"
    jsonld.limiter.wait(url)
    html = fetch_page(url, client)  # pagina web: robots.txt e ritmo per dominio
    matches = list(CARD.finditer(html))
    now = datetime.now(UTC)
    jobs: list[RawJob] = []
    for i, m in enumerate(matches):
        card_end = matches[i + 1].start() if i + 1 < len(matches) else len(html)
        loc = LOCATION.search(html, m.end(), card_end)
        ident = re.search(r"-(\d+)/[a-z]{2}/?$", m.group(1))
        jobs.append(RawJob(source_kind="ats", fetched_at=now, title=html_text(m.group(2)),
                           location=html_text(loc.group(1)) if loc else None, url=m.group(1),
                           apply_url=m.group(1), apply_channel="form",
                           external_id=f"inrecruiting:{tenant}:{ident.group(1)}" if ident else None,
                           raw={"board": "inrecruiting"}))
    return jobs
