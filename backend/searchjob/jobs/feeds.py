"""RSS e Atom generici (spec js-formati §5): i feed degli annunci dichiarati nella pagina con
`<link rel="alternate" type="application/rss+xml">` (o Atom), letti con `xml.etree` e le date con `email.utils`, come
`gu_concorsi` (feedparser non serve). Si leggono quando ci sono, anche per i siti `serve_js` (dalla pagina resa, che
passa sempre dal browser per scelta dell'utente). Solo feed dello stesso sito e con parole del lavoro (il feed delle notizie di un sito WordPress non è un
elenco di annunci); un feed rotto o vietato da robots.txt resta su quel feed."""

import email.utils
import html as htmllib
import re
import urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from urllib.parse import urljoin, urlsplit

import httpx

from searchjob.jobs import manual, sitemap
from searchjob.jobs.sources.base import RawJob, html_text

MAX_FEEDS = 2  # feed letti per pagina
MAX_ITEMS = 200  # voci lette per feed
_TYPES = ("application/rss+xml", "application/atom+xml")
_LINK = re.compile(r"<link\b[^>]*>", re.I)
_ATTR = re.compile(r"""([a-z-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)
_JOB = re.compile(r"lavor|job|career|carrier|posizion|offert|annunc|vacanc|concors|bandi|selezion", re.I)
_ATOM = "{http://www.w3.org/2005/Atom}"


def _attrs(tag: str) -> dict[str, str]:
    return {m.group(1).lower(): htmllib.unescape(next(g for g in m.groups()[1:] if g is not None))
            for m in _ATTR.finditer(tag)}


def _same_site(url: str, page: str) -> bool:
    name, root = (urlsplit(url).hostname or ""), (urlsplit(page).hostname or "").removeprefix("www.")
    return bool(root) and (name == root or name.endswith("." + root))


def feed_links(html: str, page: str) -> list[str]:
    """Feed RSS/Atom degli annunci dichiarati nella pagina: stesso sito, parole del lavoro nell'indirizzo o nel
    titolo, niente feed dei commenti; al massimo `MAX_FEEDS`."""
    out: list[str] = []
    for tag in _LINK.findall(html or ""):
        attrs = _attrs(tag)
        if "alternate" not in attrs.get("rel", "").lower().split() or attrs.get("type", "").lower() not in _TYPES:
            continue
        try:
            url = urljoin(page, attrs.get("href", "").strip())
        except ValueError:
            continue  # indirizzo scritto male nella pagina
        words = f"{urlsplit(url).path} {attrs.get('title', '')}"
        if (urlsplit(url).scheme in ("http", "https") and _same_site(url, page) and _JOB.search(words)
                and not re.search(r"comment", words, re.I) and url not in out):
            out.append(url)
    return out[:MAX_FEEDS]


def _text(node: ET.Element | None) -> str | None:
    return (node.text or "").strip() or None if node is not None else None


def _date(value: str | None) -> str | None:
    """RFC 822 (RSS) o ISO 8601 (Atom) → ISO; una data che non si legge resta vuota, mai inventata."""
    if not value:
        return None
    try:
        stamp = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        try:
            stamp = datetime.fromisoformat(value)
        except ValueError:
            return None
    return stamp.isoformat()


def _item(node: ET.Element, ns: str) -> tuple[str | None, str | None, str | None, str | None]:
    """(titolo, link, testo, data) di un `item` RSS o di una `entry` Atom."""
    title = _text(node.find(f"{ns}title"))
    if ns:
        links = node.findall(f"{ns}link")
        link = next((x.get("href") for x in links if x.get("rel", "alternate") == "alternate"), None)
        body = _text(node.find(f"{ns}summary")) or _text(node.find(f"{ns}content"))
        when = _text(node.find(f"{ns}published")) or _text(node.find(f"{ns}updated"))
    else:
        link = _text(node.find("link")) or _text(node.find("guid"))
        body, when = _text(node.find("description")), _text(node.find("pubDate"))
    return title, link, body, _date(when)


def parse_feed(data: bytes, feed_url: str, kind: str) -> list[RawJob]:
    """Annunci di un feed RSS 2.0 o Atom; un file rotto, che non è un feed o che dichiara entità XML dà []."""
    if not sitemap.xml_without_entities(data):
        return []  # rotto o con entità (billion laughs, in qualunque codifica): un feed non ne dichiara
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, ValueError):
        return []
    ns = _ATOM if root.tag == f"{_ATOM}feed" else ""
    nodes = root.iter(f"{_ATOM}entry") if ns else root.iter("item")
    now, jobs = datetime.now(UTC), list[RawJob]()
    for node in nodes:
        if len(jobs) >= MAX_ITEMS:
            break
        title, link, body, when = _item(node, ns)
        try:
            url = urljoin(feed_url, (link or "").strip()) if link else None
        except ValueError:
            url = None
        if not title or not url or urlsplit(url).scheme not in ("http", "https"):
            continue
        jobs.append(RawJob(source_kind=kind, fetched_at=now, title=html_text(title), url=url, apply_url=url,
                           apply_channel="form", description=html_text(body), posted_at=when,
                           raw={"page": feed_url}))
    return jobs


def read_feeds(html: str, page: str, client: httpx.Client,
               robots: dict[str, urllib.robotparser.RobotFileParser], kind: str) -> list[RawJob]:
    """Annunci dei feed dichiarati nella pagina, con robots.txt e ritmo per dominio (`manual.fetch_response`).
    Un feed vietato, irraggiungibile o rotto si salta: gli altri si leggono lo stesso."""
    jobs: list[RawJob] = []
    for url in feed_links(html, page):
        try:
            jobs += parse_feed(manual.fetch_response(url, client, robots).content, url, kind)
        except (httpx.HTTPError, PermissionError, manual.DeadlineReached):
            continue
    return jobs
