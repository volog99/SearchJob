"""Hacker News con l'API Algolia (spec §5 «Community»), già usata da `jobs/sources/hn_hiring.py`. Solo per l'azienda
(le aziende tech ci compaiono); si tengono solo i messaggi che citano il nome intero, non le parole sparse."""

from datetime import date
from typing import Any
from urllib.parse import quote_plus

from searchjob.inquiry.collectors.common import evidence, get_json, query_name
from searchjob.inquiry.relevance import cites, fold, name_words
from searchjob.inquiry.types import CollectContext, Evidence, SourceStatus, Subject

SITE = "news.ycombinator.com"
API = "https://hn.algolia.com/api/v1/search"
HITS = 10


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _hit(hit: dict[str, Any], name: str) -> Evidence | None:
    title = str(hit.get("title") or hit.get("story_title") or "")
    text = str(hit.get("comment_text") or hit.get("story_text") or "") or title
    if not hit.get("objectID") or not cites(fold(f"{title} {text}"), name):
        return None
    return evidence("community", f"https://{SITE}/item?id={hit['objectID']}", title, text, site=SITE,
                    published_at=_day(hit.get("created_at")))


class HnCollector:
    name = "hackernews"

    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]:
        name = query_name(subject.name)
        if subject.kind != "azienda" or not name:
            return [], []
        link = f"https://hn.algolia.com/?q={quote_plus(name)}"
        try:
            data, status = get_json(ctx, API, site=SITE, link=link, params={
                "query": f'"{name}"', "tags": "(story,comment)", "hitsPerPage": HITS, "advancedSyntax": "true"})
            if status is not None:
                return [], [status]
            hits = data.get("hits") if isinstance(data, dict) else None
            found = [ev for h in hits or [] if isinstance(h, dict) if (ev := _hit(h, name_words(name))) is not None]
        except Exception:  # noqa: BLE001 - contratto: mai eccezioni fuori dal raccoglitore
            return [], [SourceStatus(site=SITE, status="errore", url=link, detail="lettura non riuscita")]
        return found, [SourceStatus(site=SITE, status="letta" if found else "vuota", url=link)]
