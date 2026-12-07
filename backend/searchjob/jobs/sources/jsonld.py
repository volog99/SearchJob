# Ispirato a ai-job-search/tools/fetch_page.py (estrazione JobPosting) e alla scansione delle sitemap
"""Pagine con dati strutturati schema.org JobPosting: aziende, agenzie, CPI. Nessuna AI, nessuna dipendenza."""

import json
import re
import time
import urllib.robotparser
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx

from searchjob.jobs import sitemap
from searchjob.jobs.manual import fetch_page, robots_for
from searchjob.jobs.models import Source
from searchjob.jobs.sources.base import (
    RawJob,
    SearchQuery,
    expand_roles,
    html_text,
    mark_read_with,
    matches_roles,
)

MAX_LISTING_URLS = 200
JOB_URL = re.compile(r"lavor|job|career|posizion|offert", re.I)
_UNITS = {"YEAR": "ral", "MONTH": "mese", "WEEK": "settimana", "DAY": "giorno", "HOUR": "ora"}


class DomainRateLimiter:
    """Al massimo una richiesta ogni `interval` secondi per dominio (di più dove `slow_down` lo chiede)."""

    def __init__(self, interval: float = 2.0, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self.interval, self.clock, self.sleep = interval, clock, sleep
        self._last: dict[str, float] = {}
        self._slow: dict[str, float] = {}
        self.sites: dict[str, float] = {}

    def slow_down(self, url: str, seconds: float) -> None:
        """Intervallo più lungo per un dominio, es. il Crawl-delay di robots.txt."""
        host = urlsplit(url).netloc
        self._slow[host] = max(seconds, self._slow.get(host, 0.0))

    def pending(self, url: str) -> float:
        """Secondi che `wait` aspetterebbe adesso per questo dominio."""
        host = urlsplit(url).netloc
        if (last := self._last.get(host)) is None:
            return 0.0
        return max(0.0, last + max(self._interval(host), self._slow.get(host, 0.0)) - self.clock())

    def set_pace(self, interval: float, sites: dict[str, float] | None = None) -> None:
        """Pausa comune e pause dei singoli siti (le sceglie l'utente in Limiti); il Crawl-delay resta un minimo."""
        self.interval, self.sites = interval, dict(sites or {})

    def _interval(self, netloc: str) -> float:
        name = netloc.lower().removeprefix("www.")
        for site, seconds in self.sites.items():
            if name == site or name.endswith("." + site):
                return seconds
        return self.interval

    def fits(self, url: str, deadline: float | None) -> bool:
        """La prossima richiesta, attesa compresa, parte entro la scadenza (senza scadenza: sempre)."""
        return deadline is None or self.clock() + self.pending(url) <= deadline

    def wait(self, url: str) -> None:
        if (delay := self.pending(url)) > 0:
            self.sleep(delay)
        self._last[urlsplit(url).netloc] = self.clock()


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
    own_url = urljoin(url, node["url"].strip()) if isinstance(node.get("url"), str) and node["url"].strip() else None
    if own_url and urlsplit(own_url).scheme not in ("http", "https"):
        own_url = None  # javascript:, data:… non sono un annuncio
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


def utc_stamp(lastmod: str) -> str:
    """`lastmod` ISO portato in UTC (senza fuso), confrontabile come testo; se non si converte resta com'è.
    Il valore viene dal sito: una data assurda (`0001-01-01T00:00:00+05:00`) non deve sollevare errori."""
    try:
        stamp = datetime.fromisoformat(lastmod)
        if stamp.tzinfo:
            stamp = stamp.astimezone(UTC).replace(tzinfo=None)
    except (ValueError, OverflowError):
        return lastmod
    return stamp.isoformat()


def utc_day(lastmod: str) -> str:
    """Giorno (AAAA-MM-GG) in UTC di un `lastmod` ISO; con fuso diverso il giorno può cambiare."""
    return utc_stamp(lastmod)[:10]


@dataclass
class SitemapRead:
    """Esito della lettura: `complete` è falso se una sitemap o sottomappa non è stata letta (errore o scadenza)."""
    entries: list[tuple[str, str | None]] = field(default_factory=list)
    complete: bool = True


@dataclass(frozen=True)
class _Plan:
    child: str | None  # filtro dei figli di un indice
    strict: bool
    since: str | None  # sottomappe con lastmod precedente: già lette
    deadline: float | None  # orologio del limitatore


def _sitemap_locs(url: str, client: httpx.Client, child: str | None = None) -> list[str]:
    """Indirizzi della sitemap (vedi `read_sitemap`)."""
    return [loc for loc, _ in read_sitemap(url, client, child).entries]


def read_sitemap(url: str, client: httpx.Client, child: str | None = None, *, strict: bool = False,
                 since: str | None = None, deadline: float | None = None) -> SitemapRead:
    """(indirizzo, lastmod) della sitemap e delle sottomappe (al massimo 20 per indice, le più recenti per prime; con
    `since` si saltano quelle con lastmod precedente). Nessuna richiesta oltre `deadline` (orologio del limitatore,
    attesa compresa). Con `strict` una sitemap principale irraggiungibile solleva l'errore invece di sembrare vuota."""
    out = SitemapRead()
    _read_into(out, url, client, _Plan(child, strict, since, deadline), 0)
    return out


def _read_into(out: SitemapRead, url: str, client: httpx.Client, plan: _Plan, depth: int) -> None:
    from searchjob.jobs import (
        webpolicy,  # import ritardato (webpolicy → dedup → sources)
    )

    if not limiter.fits(url, plan.deadline):
        out.complete = False  # tempo finito: le altre al prossimo giro
        return
    limiter.wait(url)
    try:
        r = webpolicy.safe_get(client, url)
        if r.status_code != 200:
            out.complete = False
            return
        read = sitemap.parse(r.content)  # anche gzip e testo, con tetti
    except httpx.TransportError:
        if plan.strict and depth == 0:
            raise
        out.complete = False
        return
    except (httpx.HTTPError, PermissionError):
        out.complete = False
        return
    if not read.ok:
        out.complete = False  # file rotto o tagliato a un tetto: le voci lette restano, la visita no
    entries = read.entries
    if not (read.index and depth < 2):
        out.entries += entries
        return
    subs = [(u, m) for u, m in entries if (not plan.child or re.search(plan.child, u))  # solo quelle degli annunci
            and not (plan.since and m and utc_day(m) < plan.since)]  # invariate dall'ultima visita: già lette
    subs.sort(key=lambda e: utc_stamp(e[1]) if e[1] else "", reverse=True)  # le più recenti per prime
    for sub, _ in subs[:20]:
        _read_into(out, sub, client, plan, depth + 1)
    if len(subs) > 20:
        out.complete = False


def listing_urls(base_url: str, client: httpx.Client,
                 robots: dict[str, urllib.robotparser.RobotFileParser] | None = None) -> list[str]:
    """URL di annunci dalle sitemap del sito, limitati al percorso della pagina configurata (se non è la home): quelle
    dichiarate in robots.txt sullo stesso host (spec js-formati §5, come Crawlee), altrimenti `/sitemap.xml`."""
    parts = urlsplit(base_url)
    prefix = parts.path.rstrip("/")
    declared = robots_for(base_url, client, robots if robots is not None else {}).site_maps() or []
    maps = [m for m in declared if urlsplit(m).netloc == parts.netloc][:5] or [f"{parts.scheme}://{parts.netloc}/sitemap.xml"]
    found: list[str] = []
    for sitemap_url in maps:  # tetto pieno: le altre sitemap non si scaricano
        found += [u for u in _sitemap_locs(sitemap_url, client) if JOB_URL.search(urlsplit(u).path)
                  and (not prefix or urlsplit(u).path.startswith(prefix))]
        if len(found) >= MAX_LISTING_URLS:
            break
    return found[:MAX_LISTING_URLS]


class JsonLdAdapter:
    kind = "jsonld"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        url = source.config.get("url")
        if not url:
            raise ValueError("Indica l'indirizzo della pagina degli annunci")
        robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        if source.config.get("non_strutturata"):  # niente JSON-LD: lettura con l'Estrattore AI
            return self._with_ai(source, query, client, robots, url)
        jobs: list[RawJob] = []
        pages = list(dict.fromkeys([url, *listing_urls(url, client, robots)]))  # la pagina configurata sempre per prima
        broken: list[httpx.HTTPError] = []
        for page in pages:  # l'attesa per dominio la fa già fetch_page: una sola per pagina (P9)
            try:
                if page == url:
                    jobs.extend(self._main_page(source, url, client, robots))
                else:
                    jobs.extend(mark_read_with(extract_jobpostings(fetch_page(page, client, robots), page), "pagina"))
            except PermissionError:
                if page == url:
                    raise
            except httpx.HTTPError as exc:
                broken.append(exc)  # una pagina rotta non ferma le altre
        if len(broken) == len(pages):
            raise broken[0]  # nessuna pagina leggibile (rete giù): la fonte va in errore, non «0 annunci»
        roles = expand_roles(query.roles)
        return [j for j in jobs if matches_roles(j.title, roles)]

    def _main_page(self, source: Source, url: str, client: httpx.Client,
                   robots: dict[str, urllib.robotparser.RobotFileParser]) -> list[RawJob]:
        """La pagina configurata e i feed RSS/Atom degli annunci che dichiara (spec js-formati §5). Un sito `serve_js`
        passa sempre dal browser (scelta dell'utente, §4): i feed si cercano nella pagina resa e si leggono in più."""
        from searchjob.jobs import (
            feeds,
            rawdata,
            render,  # import ritardato: render → manual → questo modulo
        )

        rendered: list[RawJob] = []
        browser = bool(source.config.get(render.SERVE_JS))
        if browser:  # si riempie con JavaScript: col browser
            with rawdata.RawRun(source.id) as raw:
                html, rendered = render.read_page(url, None, self.kind, client=client, robots=robots,
                                                  company=source.name or None, raw=raw)
        else:
            html = fetch_page(url, client, robots)
        page = mark_read_with(extract_jobpostings(html, url), "browser" if browser else "pagina")
        return page + rendered + feeds.read_feeds(html, url, client, robots, self.kind)

    @staticmethod
    def _with_ai(source: Source, query: SearchQuery, client: httpx.Client,
                 robots: dict[str, urllib.robotparser.RobotFileParser], url: str) -> list[RawJob]:
        from sqlmodel import Session

        from searchjob.core.db import engine
        from searchjob.jobs import rawdata, render
        from searchjob.jobs.sources.extract_ai import local_turn, source_postings

        with Session(engine) as session:
            local_turn(session, source.profile_id)  # tetto del modello locale pieno: la pagina non si scarica
        found: list[RawJob] = []
        browser = bool(source.config.get(render.SERVE_JS))
        if browser:  # fuori dalla sessione: nessuna lettura aperta durante la rete
            with rawdata.RawRun(source.id) as raw:
                html, found = render.read_page(url, None, "jsonld", client=client, robots=robots,
                                               company=source.name or None, raw=raw)
        else:
            html = fetch_page(url, client, robots)
        with Session(engine) as session:
            jobs = mark_read_with(source_postings(session, source, html, url, query.roles, client=client,
                                                  robots=robots), "browser" if browser else "pagina") + found
        roles = expand_roles(query.roles)
        return [j for j in jobs if matches_roles(j.title, roles)]
