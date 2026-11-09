"""Adattatore `public_endpoint`: legge il JSON che il sito stesso usa (spec Fonti intelligenti §2, metodo 2).

Solo GET tramite `webpolicy.safe_get` (niente rete privata); la chiave, se c'è, è quella pubblica di sola
ricerca scritta nella pagina. Le chiavi non seguono i reindirizzamenti verso altri siti."""

from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode, urljoin, urlsplit, urlunsplit

import httpx

from searchjob.jobs.endpoint_probe import job_list
from searchjob.jobs.models import Source
from searchjob.jobs.sources.base import RawJob, SearchQuery

_QUERY = ("query", "q", "keywords", "keyword", "search", "what")
_WHERE = ("location", "loc", "where", "city", "dove")
_FIELDS = {
    "title": ("title", "titolo", "jobTitle", "job_title", "name", "position"),
    "url": ("url", "link", "absolute_url", "jobUrl", "applyUrl", "permalink"),
    "company": ("company", "companyName", "company_name", "azienda", "employer"),
    "location": ("location", "city", "sede", "locationName", "luogo"),
    "posted_at": ("published_at", "publishedAt", "datePosted", "date", "created_at", "createdAt"),
    "description": ("description", "descrizione", "summary", "body"),
}


def _first(item: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = item.get(key)
        if isinstance(value, dict):
            value = value.get("name") or value.get("city")
        if isinstance(value, (str, int, float)) and str(value).strip():
            return str(value).strip()
    return None


def _request_url(endpoint: dict[str, Any], query: SearchQuery) -> str:
    params = dict(endpoint.get("params") or {})
    for key in params:
        if key in _QUERY and query.roles:
            params[key] = query.roles[0]
        elif key in _WHERE and query.zone:
            params[key] = query.zone
    parts = urlsplit(endpoint["url"])
    return urlunsplit(parts._replace(query=urlencode(params)))


class PublicEndpointAdapter:
    kind = "public_endpoint"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        endpoint = source.config.get("endpoint") or {}
        if not endpoint.get("url") or endpoint.get("method", "GET") != "GET":
            raise ValueError("Endpoint pubblico non configurato")
        from sqlmodel import Session

        from searchjob.core.db import engine
        from searchjob.jobs.limits import limits
        from searchjob.jobs.manual import fetch_response

        with Session(engine) as session:
            lim = limits(session)
        # portali esclusi, rete privata e robots.txt valgono anche per le API pubbliche
        response = fetch_response(_request_url(endpoint, query), client, respect_robots=lim.respect_robots, lim=lim,
                                  headers=endpoint.get("headers") or None)
        site = source.config.get("url") or endpoint["url"]
        jobs: list[RawJob] = []
        for item in job_list(response.json()):
            fields = {name: _first(item, keys) for name, keys in _FIELDS.items()}
            if not fields["title"]:
                continue
            url = urljoin(site, fields.pop("url")) if fields.get("url") else None
            jobs.append(RawJob(source_kind=self.kind, fetched_at=datetime.now(UTC), url=url,
                               company=fields["company"] or source.name or None,
                               **{k: v for k, v in fields.items() if k not in ("url", "company")}))
        return jobs
