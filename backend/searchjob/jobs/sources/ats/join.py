# Adattato da career-ops/providers/join.mjs (MIT, © 2026 Santiago Fernández de Valderrama, commit d13fbc1).
# Differenze: l'id dell'azienda si legge anche da `island-page-data` (la pagina di join.com non ha più
# `__NEXT_DATA__`, verificato il 05/12/2026); niente cache dell'id né nuovi tentativi; luoghi in italiano.
"""join.com: l'id dell'azienda dalla pagina `join.com/companies/<slug>`, poi gli annunci dall'endpoint GraphQL di sola
lettura che la pagina stessa chiama (`publicJobs`, indirizzo fisso di join.com, pagine da 100 con un tetto)."""

import json
import re
import urllib.robotparser
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

import httpx

from searchjob.jobs import manual
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.ats.common import REMOTE, TIMEOUT, AtsError, place
from searchjob.jobs.sources.base import RawJob, SearchQuery, html_text

GRAPHQL = "https://join.com/candidate-api/graphql"
PAGE_SIZE = 100  # il server non ne dà di più
MAX_PAGES = 5  # 500 annunci per azienda: oltre si legge al giro dopo
MAX_BYTES = 10 * 1024 * 1024  # byte di una risposta letta (come `webpolicy.MAX_BYTES`)
_SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_SCRIPT = re.compile(r"<script\b[^>]*\bid=[\"'](__NEXT_DATA__|island-page-data)[\"'][^>]*>([\s\S]*?)</script>", re.I)
QUERY = """query PublicJobsList($input: PublicJobsQueryInput!) {
  publicJobs(input: $input) {
    items { id title createdAt descriptionHtml workplaceType remoteType remoteRegion { name }
            city { cityName countryName } country { name } }
    pageInfo { pageCount }
  }
}"""


def company_id(html: str) -> int | None:
    """Id numerico dell'azienda dai dati della pagina (`island-page-data` o, nelle pagine vecchie, `__NEXT_DATA__`)."""
    for name, text in _SCRIPT.findall(html or ""):
        try:
            data = json.loads(text)
        except (ValueError, RecursionError):
            continue
        if not isinstance(data, dict):
            continue
        if name == "__NEXT_DATA__":
            props = (data.get("props") or {}).get("pageProps") or {}
            page = props.get("pageData") or props.get("initialState") or {}
        else:
            page = data.get("pageData") or {}
        ident = (page.get("company") or {}).get("id") if isinstance(page, dict) else None
        if isinstance(ident, int) and not isinstance(ident, bool) and ident > 0:
            return ident
    return None


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def location(job: dict[str, Any]) -> str | None:
    """Come la pagina dell'azienda: città e paese; da remoto solo l'area in cui si può lavorare."""
    city = _text((job.get("city") or {}).get("cityName"))
    country = _text((job.get("country") or {}).get("name")) or _text((job.get("city") or {}).get("countryName"))
    if job.get("workplaceType") == "REMOTE":
        area = {"ANYWHERE": "tutto il mondo", "REGION": _text((job.get("remoteRegion") or {}).get("name"))}.get(
            str(job.get("remoteType")), country)
        return f"{REMOTE} ({area})" if area else REMOTE
    where = place(city, country)
    if job.get("workplaceType") == "HYBRID":
        return f"{where} (ibrido)" if where else "Ibrido"
    return where


def _date(value: Any) -> str | None:
    try:
        datetime.fromisoformat(str(value))
    except ValueError:
        return None
    return str(value)


def _page(client: httpx.Client, company: int, number: int) -> tuple[list[Any], int]:
    from searchjob.jobs import (
        webpolicy,  # import ritardato: webpolicy → dedup → sources → questo modulo
    )

    jsonld.limiter.wait(GRAPHQL)  # ritmo per dominio, come le pagine
    request = client.build_request("POST", GRAPHQL, timeout=TIMEOUT, json={
        "operationName": "PublicJobsList", "query": QUERY,
        "variables": {"input": {"companyId": company, "paginationPage": {"page": number, "pageSize": PAGE_SIZE},
                                "filters": {}}}})
    r = webpolicy._read_capped(client.send(request, stream=True, follow_redirects=False), MAX_BYTES)
    r.raise_for_status()
    data = r.json()
    if data.get("errors"):
        raise AtsError("join.com non ha dato gli annunci (troppe richieste o richiesta rifiutata): si riprova "
                         "al prossimo giro")
    jobs = ((data.get("data") or {}).get("publicJobs")) or {}
    items, count = jobs.get("items"), (jobs.get("pageInfo") or {}).get("pageCount")
    if not isinstance(items, list) or not isinstance(count, int) or count < 0:
        raise AtsError("risposta di join.com di forma inattesa")
    return items, count


def fetch(tenant: str, _query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    if not _SLUG.fullmatch(tenant):
        raise AtsError("azienda di join.com non valida")
    robots: dict[str, urllib.robotparser.RobotFileParser] = {}  # robots.txt letto una volta
    page_url = f"https://join.com/companies/{quote(tenant)}"
    company = company_id(manual.fetch_page(page_url, client, robots))  # robots.txt e ritmo come ogni pagina
    if company is None:
        raise AtsError("identificativo dell'azienda non trovato nella pagina di join.com")
    if manual.respects_robots() and not manual.robots_for(GRAPHQL, client, robots).can_fetch(manual.USER_AGENT, GRAPHQL):
        raise manual.RobotsDisallowed(GRAPHQL)
    items: list[Any] = []
    number, count = 1, 1
    while number <= min(count, MAX_PAGES):
        found, count = _page(client, company, number)
        items += found
        number += 1
    now = datetime.now(UTC)
    jobs = []
    for job in items:
        if not isinstance(job, dict):
            continue
        ident, title = job.get("id"), _text(job.get("title"))
        if not isinstance(ident, int) or isinstance(ident, bool) or not title:
            continue  # riga rotta: si scarta, il resto della bacheca resta
        url = f"{page_url}/{ident}"  # l'id resta lo stesso per tutta la vita dell'annuncio
        jobs.append(RawJob(source_kind="ats", fetched_at=now, title=title, location=location(job),
                           description=html_text(job.get("descriptionHtml")), url=url, apply_url=url,
                           apply_channel="form", posted_at=_date(job.get("createdAt")),
                           external_id=f"join:{tenant}:{ident}", raw={"board": "join"}))
    return jobs
