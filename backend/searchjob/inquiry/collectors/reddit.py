"""Reddit con l'API ufficiale (spec §5 «Community»), con le credenziali che l'utente ha già messo per le recensioni
delle fonti (`api:reddit`). Solo azienda e agenzia; senza credenziali `saltata` con il link alla ricerca."""

from collections.abc import Callable
from datetime import date
from typing import Any
from urllib.parse import quote_plus

import httpx

from searchjob.core import keys
from searchjob.inquiry.collectors.common import (
    evidence,
    query_name,
    request_timeout,
    wants_company,
)
from searchjob.inquiry.policy import blocked
from searchjob.inquiry.types import CollectContext, Evidence, SourceStatus, Subject
from searchjob.jobs import search_reddit_name

SITE = "reddit.com"
TOKEN_URL = "https://www.reddit.com/api/v1/access_token"  # come `jobs/sources/reddit.py`: per ritmo e blocchi
SEARCH_URL = "https://oauth.reddit.com/search"
PER_SUBJECT = 10


class _Blocked(Exception):
    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


def saved_creds() -> dict[str, Any] | None:
    """Credenziali Reddit della cassaforte; cassaforte bloccata o assente = nessuna (la fonte è `saltata`)."""
    try:
        return keys.get_key("reddit")
    except Exception:  # noqa: BLE001 - cassaforte bloccata o database occupato: Reddit si salta, il resto prosegue
        return None


def _day(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


class RedditCollector:
    name = "reddit"

    def __init__(self, creds: Callable[[], dict[str, Any] | None] = saved_creds) -> None:
        self.creds = creds

    def collect(self, subject: Subject, ctx: CollectContext) -> tuple[list[Evidence], list[SourceStatus]]:
        if not wants_company(subject):
            return [], []
        name = query_name(subject.name)
        link = "https://www.reddit.com/search/?q=" + quote_plus(f'"{name}"')
        if ctx.expired():
            return [], [SourceStatus(site=SITE, status="saltata", url=link, detail="tempo finito")]
        for url in (TOKEN_URL, SEARCH_URL):
            if url in ctx.blocked:
                return [], [SourceStatus(site=SITE, status="bloccata", url=link, detail=ctx.blocked.reason(url))]
        creds = self.creds()
        if not creds:
            return [], [SourceStatus(site=SITE, status="saltata", url=link, detail="credenziali di Reddit non inserite")]

        def check(response: httpx.Response) -> None:
            hit, why = blocked(response.status_code, response.text, response.headers)
            if hit:
                for url in (TOKEN_URL, SEARCH_URL):
                    ctx.blocked.add(url, why)
                raise _Blocked(why)

        try:
            with ctx.limiter.slot(SEARCH_URL, ctx.deadline) as ok:
                if not ok:
                    return [], [SourceStatus(site=SITE, status="saltata", url=link, detail="tempo finito")]
                keys.record_use(creds.get("_id"), 2)  # token + ricerca (§6.5)
                posts = search_reddit_name(name, client=ctx.client, creds=creds, limit=PER_SUBJECT, check=check,
                                           timeout=request_timeout(ctx))
        except _Blocked as exc:
            return [], [SourceStatus(site=SITE, status="bloccata", url=link, detail=exc.why)]
        except Exception:  # noqa: BLE001 - rete, JSON inatteso, credenziali incomplete: mai fuori dal raccoglitore
            return [], [SourceStatus(site=SITE, status="errore", url=link, detail="Reddit non risponde")]
        found = [ev for p in posts
                 if (ev := evidence("community", p.url, "", p.excerpt, site=SITE,
                                    published_at=_day(p.published_at))) is not None]
        return found, [SourceStatus(site=SITE, status="letta" if found else "vuota", url=link)]
