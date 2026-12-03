# Ispirato a ai-job-search/tools/fetch_page.py (estrazione JobPosting) e alla scansione delle sitemap
"""Pagine con dati strutturati schema.org JobPosting: aziende, agenzie, CPI. Nessuna AI, nessuna dipendenza."""

import json
import re
import time
import urllib.robotparser
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlsplit

import httpx

from searchjob.jobs.manual import fetch_page
from searchjob.jobs.models import Source
from searchjob.jobs.sources.base import (
    RawJob,
    SearchQuery,
    expand_roles,
    html_text,
    matches_roles,
)

MAX_LISTING_URLS = 200
JOB_URL = re.compile(r"lavor|job|career|posizion|offert", re.I)
_UNITS = {"YEAR": "ral", "MONTH": "mese", "WEEK": "settimana", "DAY": "giorno", "HOUR": "ora"}


class DomainRateLimiter:
    """Al massimo una richiesta ogni `interval` secondi per dominio."""

    def __init__(self, interval: float = 2.0, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.interval, self.clock, self.sleep = interval, clock, sleep
        self._last: dict[str, float] = {}

    def wait(self, url: str) -> None:
        host = urlsplit(url).netloc
        if (last := self._last.get(host)) is not None:
            delay = last + self.interval - self.clock()
            if delay > 0:
                self.sleep(delay)
        self._last[host] = self.clock()


limiter = DomainRateLimiter()


class _LdScripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[str] = []
        self._in = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._in = tag == "script" and (dict(attrs).get("type") or "").lower() == "application/ld+json"
        if self._in:
            self.blocks.append("")

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in = False

    def handle_data(self, data: str) -> None:
        if self._in:
            self.blocks[-1] += data


def _nodes(data: Any) -> Iterator[dict[str, Any]]:
    if isinstance(data, list):
        for item in data:
            yield from _nodes(item)
    elif isinstance(data, dict):
        yield data
        if "@graph" in data:
            yield from _nodes(data["@graph"])


def _is_job(node: dict[str, Any]) -> bool:
    kind = node.get("@type")
    return "JobPosting" in (kind if isinstance(kind, list) else [kind])


def _text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, dict):
        value = value.get("name") or value.get("value")
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value if v)
    return html_text(str(value))


def _location(value: Any) -> str | None:
    places = value if isinstance(value, list) else [value]
    for place in places:
        address = place.get("address") if isinstance(place, dict) else None
        if isinstance(address, dict):
            parts = [address.get("addressLocality"), address.get("addressRegion")]
            return ", ".join(p for p in parts if p) or None
        if isinstance(address, str):
            return address
    return None


def _amount(value: Any) -> float | None:
    """Numero o testo, anche all'italiana: «1.400», «1.200,50», «1400.5»."""
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value or "").strip().replace("€", "").replace(" ", "")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?|\d+,\d+", text):
        text = text.replace(".", "").replace(",", ".")
    try:
        return float(text) if text else None
    except ValueError:
        return None


def _salary(value: Any) -> tuple[float | None, float | None, str | None]:
    if not isinstance(value, dict):
        return None, None, None
    inner = value.get("value", value)
    if not isinstance(inner, dict):
        inner = {"value": inner}
    low = _amount(inner.get("minValue", inner.get("value")))
    high = _amount(inner.get("maxValue", inner.get("value")))
    if low is None and high is None:
        return None, None, None
    return low, high, _UNITS.get(str(inner.get("unitText") or value.get("unitText") or "").upper())


def _identifier(value: Any, page: str) -> str | None:
    """ID dell'annuncio (il `value` di un PropertyValue, non il `name`), con dominio per non collidere."""
    if isinstance(value, dict):
        value = value.get("value") or value.get("@id")
    if isinstance(value, list):
        value = value[0] if value else None
    ident = _text(value)
    return f"jsonld:{(urlsplit(page).hostname or '').removeprefix('www.')}:{ident}" if ident else None


def _posting(node: dict[str, Any], url: str) -> RawJob:
    low, high, unit = _salary(node.get("baseSalary"))
    own_url = node.get("url") if isinstance(node.get("url"), str) else None
    return RawJob(source_kind="jsonld", fetched_at=datetime.now(UTC), title=_text(node.get("title")),
                  company=_text(node.get("hiringOrganization")), location=_location(node.get("jobLocation")),
                  description=_text(node.get("description")), contract=_text(node.get("employmentType")),
                  salary_min=low, salary_max=high, salary_unit=unit, url=own_url, apply_url=own_url or url,
                  apply_channel="form", posted_at=_text(node.get("datePosted")),
                  expires_at=_text(node.get("validThrough")),
                  external_id=_identifier(node.get("identifier"), url), raw={"page": url})


def strip_json_comments(text: str) -> str:
    """Toglie i commenti `//` fino a fine riga fuori dalle stringhe (JSON-LD «tollerante», es. Umana)."""
    out: list[str] = []
    in_string = escaped = False
    i = 0
    while i < len(text):
        ch = text[i]
        if in_string:
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string, escaped = True, False
            out.append(ch)
        elif text.startswith("//", i):
            while i < len(text) and text[i] != "\n":
                i += 1
            continue
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def extract_jobpostings(html: str, url: str) -> list[RawJob]:
    parser = _LdScripts()
    parser.feed(html or "")
    jobs: list[RawJob] = []
    for block in parser.blocks:
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            try:
                data = json.loads(strip_json_comments(block))
            except json.JSONDecodeError:
                continue
        for node in (n for n in _nodes(data) if _is_job(n)):
            try:
                jobs.append(_posting(node, url))
            except (ValueError, TypeError, AttributeError):  # un elemento anomalo non ferma gli altri
                continue
    return jobs


def _sitemap_locs(url: str, client: httpx.Client, depth: int = 0, child: str | None = None,
                  strict: bool = False) -> list[str]:
    """Indirizzi della sitemap (e delle sottomappe). Con `strict` una sitemap irraggiungibile (rete giù) solleva
    l'errore invece di sembrare vuota: serve a chi la usa come elenco principale degli annunci."""
    from searchjob.jobs import (
        webpolicy,  # import ritardato (webpolicy → dedup → sources)
    )

    limiter.wait(url)
    try:
        r = webpolicy.safe_get(client, url)
        if r.status_code != 200:
            return []
        root = ET.fromstring(r.content)
    except httpx.TransportError:
        if strict:
            raise
        return []
    except (httpx.HTTPError, ET.ParseError, PermissionError):
        return []
    locs = [el.text.strip() for el in root.iter() if el.tag.endswith("loc") and el.text]
    if root.tag.endswith("sitemapindex") and depth < 2:
        subs = [u for u in locs if not child or re.search(child, u)]  # solo le sottomappe degli annunci
        return [u for sub in subs[:20] for u in _sitemap_locs(sub, client, depth + 1, child)]
    return locs


def listing_urls(base_url: str, client: httpx.Client) -> list[str]:
    """URL di annunci dalla sitemap, limitati al percorso della pagina configurata (se non è la home)."""
    parts = urlsplit(base_url)
    prefix = parts.path.rstrip("/")
    locs = _sitemap_locs(f"{parts.scheme}://{parts.netloc}/sitemap.xml", client)
    return [u for u in locs if JOB_URL.search(urlsplit(u).path)
            and (not prefix or urlsplit(u).path.startswith(prefix))][:MAX_LISTING_URLS]


class JsonLdAdapter:
    kind = "jsonld"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        url = source.config.get("url")
        if not url:
            raise ValueError("Indica l'indirizzo della pagina degli annunci")
        robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        if source.config.get("non_strutturata"):  # niente JSON-LD: lettura con l'Estrattore AI
            return self._with_ai(source, query, fetch_page(url, client, robots), url)
        jobs: list[RawJob] = []
        pages = list(dict.fromkeys([url, *listing_urls(url, client)]))  # la pagina configurata sempre per prima
        broken: list[httpx.HTTPError] = []
        for page in pages:  # l'attesa per dominio la fa già fetch_page: una sola per pagina (P9)
            try:
                jobs.extend(extract_jobpostings(fetch_page(page, client, robots), page))
            except PermissionError:
                if page == url:
                    raise
            except httpx.HTTPError as exc:
                broken.append(exc)  # una pagina rotta non ferma le altre
        if len(broken) == len(pages):
            raise broken[0]  # nessuna pagina leggibile (rete giù): la fonte va in errore, non «0 annunci»
        roles = expand_roles(query.roles)
        return [j for j in jobs if matches_roles(j.title, roles)]

    @staticmethod
    def _with_ai(source: Source, query: SearchQuery, html: str, url: str) -> list[RawJob]:
        from sqlmodel import Session

        from searchjob.core.db import engine
        from searchjob.jobs.sources.extract_ai import extract_postings

        with Session(engine) as session:
            jobs = extract_postings(session, source.profile_id, html, url)
        roles = expand_roles(query.roles)
        return [j for j in jobs if matches_roles(j.title, roles)]
