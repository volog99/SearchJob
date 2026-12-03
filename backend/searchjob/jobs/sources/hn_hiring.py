"""Hacker News «Who is hiring?» (API pubblica di Algolia per HN): il filone del mese, un annuncio per commento.
L'intestazione («Azienda | Ruolo | Luogo | …», prima del primo `<p>`) si legge con regole locali, senza AI: costa
zero token anche con 150 commenti al mese. Si tengono gli annunci aperti all'Italia, all'Europa o al mondo."""

import re
from datetime import UTC, datetime
from html import unescape
from typing import Any

import httpx

from searchjob.core.errors import friendly
from searchjob.jobs.models import Source
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text
from searchjob.jobs.sources.remote_common import (
    MAX_PER_SOURCE,
    europe_ok,
    mostly_german,
    wanted,
)

SEARCH = "https://hn.algolia.com/api/v1/search_by_date"
ITEM = "https://hn.algolia.com/api/v1/items/"
_THREAD = re.compile(r"^Ask HN: Who is hiring\?", re.I)


def _get(client: httpx.Client, url: str, params: dict[str, Any] | None = None) -> Any:
    try:
        response = client.get(url, params=params, timeout=30)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Hacker News non risponde: {friendly(exc)}") from None
    return response.json()


def header(text: str | None) -> list[str]:
    """Parti dell'intestazione del commento: il testo prima del primo paragrafo, diviso sulle barre."""
    first = re.split(r"<p>", text or "", maxsplit=1, flags=re.I)[0]
    plain = unescape(re.sub(r"<[^>]+>", " ", first))
    return [p.strip() for p in plain.split("|") if p.strip()]


def _job(comment: dict[str, Any], parts: list[str], where: str, now: datetime) -> RawJob:
    link = f"https://news.ycombinator.com/item?id={comment['id']}"
    return RawJob(source_kind="hn_hiring", fetched_at=now, external_id=f"hn:{comment['id']}",
                  title=parts[1] if len(parts) > 1 else parts[0], company=parts[0] if len(parts) > 1 else None,
                  location=where, url=link, apply_url=link, description=html_text(comment.get("text")),
                  posted_at=comment.get("created_at"),
                  raw={"board": "hn_hiring", "attribution": "via Hacker News"})


class HnHiringAdapter:
    kind = "hn_hiring"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        now = datetime.now(UTC)
        hits = _get(client, SEARCH, {"tags": "story,author_whoishiring", "hitsPerPage": 5}).get("hits") or []
        thread = next((h for h in hits if _THREAD.match(h.get("title") or "")), None)
        if thread is None:
            return []
        comments = _get(client, f"{ITEM}{thread['objectID']}").get("children") or []
        jobs: list[RawJob] = []
        for comment in comments:
            parts = header(comment.get("text"))
            where = next((p for p in parts[1:] if europe_ok(p, remote=False)), None)
            if not (comment.get("id") and parts and where):
                continue
            job = _job(comment, parts, where, now)
            if not mostly_german(job.description) and wanted(job.title, query):
                jobs.append(job)
        return jobs[:MAX_PER_SOURCE]
