"""RSS e Atom generici (spec js-formati §5): feed degli annunci trovati nella pagina (`<link rel="alternate">`), letti
con `xml.etree` e `email.utils`; anche per i siti `serve_js` (dalla pagina resa). Nessuna rete vera."""

import uuid

import httpx
import pytest

from searchjob.core.config import settings
from searchjob.jobs import feeds, render
from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, get_adapter, jsonld

PAGE = "https://www.dittafinta.it/lavora-con-noi"
HEAD = ('<link rel="alternate" type="application/rss+xml" title="Lavoro" href="https://altrosito.it/lavoro.rss">'
        '<link rel="alternate" type="application/rss+xml" title="Offerte di lavoro" href="/feed/offerte.xml">'
        '<link rel="alternate" type="application/rss+xml" title="Notizie" href="/feed/">'
        '<link rel="alternate" type="application/rss+xml" title="Commenti alle offerte" href="/comments/feed/">'
        '<link rel="alternate" type="application/atom+xml" href="https://www.dittafinta.it/jobs.atom">'
        '<link rel="stylesheet" href="/lavoro.css">')
HTML = f'<html><head><meta charset="utf-8">{HEAD}</head><body><div id="app"></div></body></html>'
RSS = b"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Offerte</title>
<item><title>Magazziniere &amp; carrellista</title><link>/lavoro/magazziniere-1</link>
<description>&lt;p&gt;Turni &lt;b&gt;diurni&lt;/b&gt;.&lt;/p&gt;</description><pubDate>Fri, 20 Nov 2026 09:00:00 +0100</pubDate>
<guid>https://www.dittafinta.it/lavoro/magazziniere-1</guid></item>
<item><title>Cuoco</title><link>https://www.dittafinta.it/lavoro/cuoco-2</link><pubDate>data rotta</pubDate></item>
<item><title>Senza link</title></item>
<item><title>Link strano</title><link>javascript:alert(1)</link></item>
</channel></rss>"""
ATOM = b"""<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom"><title>Lavoro</title>
<entry><title type="html">Autista</title><link rel="alternate" href="https://www.dittafinta.it/lavoro/autista-3"/>
<link rel="enclosure" href="https://www.dittafinta.it/bando.pdf"/><updated>2026-11-21T10:00:00Z</updated>
<summary>Patente C.</summary></entry></feed>"""


@pytest.fixture(autouse=True)
def _setup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", True)
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))


def test_only_job_feeds_of_the_same_site() -> None:
    assert feeds.feed_links(HTML, PAGE) == ["https://www.dittafinta.it/feed/offerte.xml",
                                            "https://www.dittafinta.it/jobs.atom"]
    assert feeds.feed_links("", PAGE) == [] and feeds.feed_links("<html><head></head></html>", PAGE) == []


def test_rss_items() -> None:
    jobs = feeds.parse_feed(RSS, "https://www.dittafinta.it/feed/offerte.xml", "jsonld")
    assert [(j.title, j.url) for j in jobs] == [
        ("Magazziniere & carrellista", "https://www.dittafinta.it/lavoro/magazziniere-1"),
        ("Cuoco", "https://www.dittafinta.it/lavoro/cuoco-2")]  # senza link o con link non web: scartati
    first = jobs[0]
    assert first.description == "Turni diurni." and first.posted_at == "2026-11-20T09:00:00+01:00"
    assert first.apply_url == first.url and first.source_kind == "jsonld" and jobs[1].posted_at is None
    assert first.raw == {"page": "https://www.dittafinta.it/feed/offerte.xml"}


def test_atom_entries() -> None:
    [job] = feeds.parse_feed(ATOM, "https://www.dittafinta.it/jobs.atom", "recipe_page")
    assert (job.title, job.url, job.description) == ("Autista", "https://www.dittafinta.it/lavoro/autista-3",
                                                     "Patente C.")
    assert job.posted_at == "2026-11-21T10:00:00+00:00"


@pytest.mark.parametrize("data", [
    b"", b"<html><body>non un feed</body></html>", b"<rss><channel><item><title>x",
    b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;">]>'
    b"<rss><channel><item><title>&b;</title><link>https://www.dittafinta.it/x</link></item></channel></rss>",
    # la stessa bomba in UTF-16: i byte non contengono «<!ENTITY» in ASCII
    ('<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE r [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;">]>'
     "<rss><channel><item><title>&b;</title><link>https://www.dittafinta.it/x</link></item></channel></rss>"
     ).encode("utf-16"),
])
def test_broken_or_dangerous_feeds_give_nothing(data: bytes) -> None:
    assert feeds.parse_feed(data, "https://www.dittafinta.it/feed.xml", "jsonld") == []


def test_items_have_a_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(feeds, "MAX_ITEMS", 2)
    many = b"<rss><channel>" + b"".join(
        b"<item><title>Offerta %d</title><link>https://www.dittafinta.it/l/%d</link></item>" % (i, i)
        for i in range(5)) + b"</channel></rss>"
    assert len(feeds.parse_feed(many, "https://www.dittafinta.it/feed.xml", "jsonld")) == 2


def _client(files: dict[str, tuple[int, bytes, str]], asked: list[str]) -> httpx.Client:
    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        status, body, ctype = files.get(str(request.url), (404, b"", "text/plain"))
        return httpx.Response(status, content=body, headers={"content-type": ctype})

    return httpx.Client(transport=httpx.MockTransport(answer))


ROBOTS = (200, b"User-agent: *\nDisallow: /privato/", "text/plain")


def test_one_broken_feed_does_not_stop_the_other() -> None:
    asked: list[str] = []
    client = _client({"https://www.dittafinta.it/robots.txt": ROBOTS,
                      "https://www.dittafinta.it/feed/offerte.xml": (500, b"", "text/plain"),
                      "https://www.dittafinta.it/jobs.atom": (200, ATOM, "application/atom+xml")}, asked)
    jobs = feeds.read_feeds(HTML, PAGE, client, {}, "jsonld")
    assert [j.title for j in jobs] == ["Autista"]


@pytest.mark.usefixtures("robots_on")
def test_robots_forbidden_feed_is_not_read() -> None:
    asked: list[str] = []
    html = HTML.replace("/feed/offerte.xml", "/privato/offerte.xml")
    client = _client({"https://www.dittafinta.it/robots.txt": ROBOTS}, asked)
    feeds.read_feeds(html, PAGE, client, {}, "jsonld")
    assert "https://www.dittafinta.it/privato/offerte.xml" not in asked


def _source(**config: object) -> Source:
    return Source(profile_id=uuid.uuid4(), kind="jsonld", config={"url": PAGE, **config})


def test_jsonld_source_reads_the_feeds_of_its_page() -> None:
    asked: list[str] = []
    client = _client({"https://www.dittafinta.it/robots.txt": ROBOTS,
                      PAGE: (200, HTML.encode(), "text/html; charset=utf-8"),
                      "https://www.dittafinta.it/feed/offerte.xml": (200, RSS, "application/rss+xml")}, asked)
    jobs = get_adapter("jsonld").fetch(_source(), SearchQuery(), client=client)
    assert sorted(j.title for j in jobs) == ["Cuoco", "Magazziniere & carrellista"]


def test_serve_js_site_reads_the_feeds_of_the_rendered_page(monkeypatch: pytest.MonkeyPatch) -> None:
    """Il sito `serve_js` passa sempre dal browser (scelta dell'utente): i feed della pagina resa si leggono in più,
    senza scaricare di nuovo la pagina statica."""
    rendered: list[str] = []

    def fake_render(url: str, *args: object, **kwargs: object) -> tuple[str, list]:  # type: ignore[type-arg]
        rendered.append(url)
        return HTML, []

    monkeypatch.setattr(render, "read_page", fake_render)
    asked: list[str] = []
    client = _client({"https://www.dittafinta.it/robots.txt": ROBOTS,
                      "https://www.dittafinta.it/feed/offerte.xml": (200, RSS, "application/rss+xml")}, asked)
    jobs = get_adapter("jsonld").fetch(_source(serve_js=True), SearchQuery(), client=client)
    assert rendered == [PAGE] and PAGE not in asked
    assert sorted(j.title for j in jobs) == ["Cuoco", "Magazziniere & carrellista"]
