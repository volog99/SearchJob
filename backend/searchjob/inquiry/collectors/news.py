"""Notizie da GDELT DOC 2.0 (spec §5 «Notizie e inchieste»): gratis, senza chiave, titoli con data e testata.
Solo azienda e agenzia; la persona non arriva mai qui."""

from datetime import date
from typing import Any
from urllib.parse import quote_plus

from searchjob.inquiry.collectors.common import (
    each,
    evidence,
    get_json,
    query_name,
    wants_company,
)
from searchjob.inquiry.types import CollectContext, Evidence, SourceStatus, Subject

SITE = "gdeltproject.org"
API = "https://api.gdeltproject.org/api/v2/doc/doc"
MAX_RECORDS = 15


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:8])  # «20261201T081500Z»: la parte della data, in UTC
    except ValueError:
        return None


def _article(item: dict[str, Any]) -> Evidence | None:
    if not item.get("url"):
        return None
    return evidence("notizie", str(item["url"]), item.get("title"), item.get("title"),
                    published_at=_day(item.get("seendate")))


class NewsCollector:
    name = "gdelt"

    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]:
        name = query_name(subject.name)
        if not wants_company(subject) or len(name) < 3:  # GDELT rifiuta le parole troppo corte
            return [], []
        link = f"https://news.google.com/search?q={quote_plus(f'"{name}"')}&hl=it&gl=IT&ceid=IT:it"
        try:
            data, status = get_json(ctx, API, site=SITE, link=link, params={
                "query": f'"{name}" sourcelang:italian', "mode": "artlist", "format": "json",
                "maxrecords": MAX_RECORDS, "sort": "datedesc"})
            if status is not None:
                return [], [status]
            articles = data.get("articles") if isinstance(data, dict) else None  # nessun risultato: `{}`
            found = each(articles, _article)
        except Exception:  # noqa: BLE001 - contratto: mai eccezioni fuori dal raccoglitore
            return [], [SourceStatus(site=SITE, status="errore", url=link, detail="lettura non riuscita")]
        return found, [SourceStatus(site=SITE, status="letta" if found else "vuota", url=link)]
