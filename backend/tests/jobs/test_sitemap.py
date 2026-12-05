"""Sitemap generiche (spec js-formati §5, parser di Crawlee): XML e indici, testo, gzip con tetto sulla dimensione
decompressa, entità rifiutate, sitemap dichiarate in robots.txt; nessuna rete vera."""

import gzip

import httpx
import pytest

from searchjob.core.config import settings
from searchjob.jobs import sitemap
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.jsonld import listing_urls

URLSET = b"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc> https://esempio.it/lavoro/magazziniere-1 </loc><lastmod>2026-11-20T09:00:00+01:00</lastmod></url>
<url><loc>https://esempio.it/lavoro/cuoco-2</loc><lastmod>ieri</lastmod></url>
<url><lastmod>2026-11-20</lastmod></url>
<url><loc>https://esempio.it/chi-siamo?a=1&amp;b=2</loc></url>
</urlset>"""
INDEX = b"""<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<sitemap><loc>https://esempio.it/sitemap-lavoro.xml.gz</loc><lastmod>2026-11-21</lastmod></sitemap>
</sitemapindex>"""


@pytest.fixture(autouse=True)
def _setup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", True)
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))


def test_urlset_entries_with_iso_lastmod_only() -> None:
    read = sitemap.parse(URLSET)
    assert not read.index and read.ok
    assert read.entries == [("https://esempio.it/lavoro/magazziniere-1", "2026-11-20T09:00:00+01:00"),
                            ("https://esempio.it/lavoro/cuoco-2", None),
                            ("https://esempio.it/chi-siamo?a=1&b=2", None)]


def test_index_and_gzip() -> None:
    read = sitemap.parse(gzip.compress(INDEX))
    assert read.index and read.entries == [("https://esempio.it/sitemap-lavoro.xml.gz", "2026-11-21")]


def test_text_sitemap_with_bom() -> None:
    text = "﻿https://esempio.it/lavoro/1\r\n\nhttps://esempio.it/lavoro/2".encode()
    assert sitemap.parse(text).entries == [
        ("https://esempio.it/lavoro/1", None), ("https://esempio.it/lavoro/2", None)]
    assert sitemap.parse(gzip.compress(text)).entries[0][0].endswith("/1")


def test_entity_declarations_are_refused() -> None:
    """Billion laughs: poche righe che diventerebbero gigabyte di testo."""
    bomb = (b'<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">]>'
            b"<urlset><url><loc>https://esempio.it/&b;</loc></url></urlset>")
    read = sitemap.parse(bomb)
    assert read.entries == [] and not read.ok


def test_gzip_bomb_is_cut_at_the_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sitemap, "MAX_SIZE", 64 * 1024)
    line = b"<url><loc>https://esempio.it/lavoro/1</loc></url>"
    data = gzip.compress(b"<urlset>" + line * 50_000 + b"</urlset>")
    read = sitemap.parse(data)
    assert not read.ok  # tagliata al tetto: le voci lette restano, la sitemap è incompleta
    assert 0 < len(read.entries) <= 64 * 1024 // len(line)


def test_entries_have_a_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sitemap, "MAX_ENTRIES", 3)
    text = "\n".join(f"https://esempio.it/lavoro/{i}" for i in range(10)).encode()
    read = sitemap.parse(text)
    assert len(read.entries) == 3 and not read.ok


@pytest.mark.parametrize("data", [b"", b"<html><body>non una sitemap</body></html>", b"<urlset><url><loc>x",
                                  b"\x1f\x8bnon gzip"])
def test_broken_or_foreign_files(data: bytes) -> None:
    read = sitemap.parse(data)
    assert read.entries == [] or not read.ok


def _client(files: dict[str, tuple[bytes, str]]) -> httpx.Client:
    def answer(request: httpx.Request) -> httpx.Response:
        body, ctype = files.get(str(request.url), (b"", ""))
        return httpx.Response(200 if ctype else 404, content=body, headers={"content-type": ctype or "text/plain"})

    return httpx.Client(transport=httpx.MockTransport(answer))


def test_listing_urls_use_the_sitemaps_declared_in_robots() -> None:
    robots = b"User-agent: *\nAllow: /\nSitemap: https://esempio.it/mappe/annunci.xml.gz\nSitemap: https://altro.it/x.xml"
    job_map = b"<urlset><url><loc>https://esempio.it/lavoro/magazziniere-1</loc></url>" \
              b"<url><loc>https://esempio.it/chi-siamo</loc></url></urlset>"
    client = _client({"https://esempio.it/robots.txt": (robots, "text/plain"),
                      "https://esempio.it/mappe/annunci.xml.gz": (gzip.compress(job_map), "application/gzip"),
                      "https://altro.it/x.xml": (job_map.replace(b"esempio", b"altro"), "application/xml")})
    assert listing_urls("https://esempio.it/", client, {}) == ["https://esempio.it/lavoro/magazziniere-1"]


def test_listing_urls_fall_back_to_sitemap_xml() -> None:
    client = _client({"https://esempio.it/robots.txt": (b"User-agent: *\nAllow: /", "text/plain"),
                      "https://esempio.it/sitemap.xml": (URLSET, "application/xml")})
    assert listing_urls("https://esempio.it/", client, {}) == ["https://esempio.it/lavoro/magazziniere-1",
                                                               "https://esempio.it/lavoro/cuoco-2"]


def test_image_loc_does_not_replace_the_page() -> None:
    """Sitemap con immagini (Yoast): `image:loc` sta dentro `image:image` e non è l'indirizzo della pagina."""
    data = (b'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            b'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"><url>'
            b"<loc>https://esempio.it/lavoro/magazziniere-1</loc><lastmod>2026-11-20</lastmod>"
            b"<image:image><image:loc>https://esempio.it/foto.jpg</image:loc></image:image></url></urlset>")
    assert sitemap.parse(data).entries == [("https://esempio.it/lavoro/magazziniere-1", "2026-11-20")]


def test_listing_stops_collecting_at_the_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "MAX_LISTING_URLS", 2)
    robots = b"User-agent: *\nSitemap: https://esempio.it/a.xml\nSitemap: https://esempio.it/b.xml"
    jobs = b"".join(b"<url><loc>https://esempio.it/lavoro/%d</loc></url>" % i for i in range(3))
    first = b"<urlset>" + jobs + b"</urlset>"
    asked: list[str] = []
    files = {"https://esempio.it/robots.txt": (robots, "text/plain"), "https://esempio.it/a.xml": (first, "text/xml"),
             "https://esempio.it/b.xml": (first, "text/xml")}

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        body, ctype = files.get(str(request.url), (b"", ""))
        return httpx.Response(200 if ctype else 404, content=body, headers={"content-type": ctype or "text/plain"})

    client = httpx.Client(transport=httpx.MockTransport(answer))
    assert len(listing_urls("https://esempio.it/", client, {})) == 2
    assert "https://esempio.it/b.xml" not in asked  # tetto pieno: la seconda sitemap non si scarica
