from pathlib import Path

import httpx

from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.jsonld import (
    DomainRateLimiter,
    extract_jobpostings,
    listing_urls,
)

FIX = Path(__file__).parents[1] / "fixtures" / "pages"
URL = "https://esempio.it/lavora/magazziniere"


def _page(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def test_single_jsonld_jobposting() -> None:
    [job] = extract_jobpostings(_page("annuncio_jsonld.html"), URL)
    assert job.title == "Magazziniere" and job.company == "Azienda Finta Spa"
    assert job.location == "Bergamo, BG" and job.url is None and job.apply_url == URL
    assert job.description == "Gestione merci in magazzino."
    assert job.contract == "FULL_TIME, TEMPORARY" and job.posted_at == "2026-11-01"
    assert job.external_id == "jsonld:esempio.it:MAG-42" and job.source_kind == "jsonld"


def test_graph_and_type_list() -> None:
    jobs = extract_jobpostings(_page("graph_jsonld.html"), URL)
    assert [(j.title, j.company, j.location) for j in jobs] == [
        ("Operaio", "Officina Finta", "Brescia"), ("Saldatore", None, None)]
    assert jobs[1].url == "https://esempio.it/lavora/saldatore"


def test_salary_and_valid_through() -> None:
    [job] = extract_jobpostings(_page("annuncio_jsonld.html"), URL)
    assert (job.salary_min, job.salary_max, job.salary_unit) == (1400, 1600, "mese")
    assert job.expires_at == "2026-12-01T23:59"
    operaio = extract_jobpostings(_page("graph_jsonld.html"), URL)[0]
    assert (operaio.salary_min, operaio.salary_max, operaio.salary_unit) == (28000, 28000, "ral")


def test_page_without_jsonld_returns_empty() -> None:
    assert extract_jobpostings(_page("senza_jsonld.html"), URL) == []
    assert extract_jobpostings("", URL) == []


def _client(routes: dict[str, str]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        body = routes.get(str(request.url))
        return httpx.Response(200, text=body) if body is not None else httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_sitemap_filters_job_urls(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(jsonld, "limiter", DomainRateLimiter(0))
    index = ('<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
             '<sitemap><loc>https://esempio.it/sitemap-pagine.xml</loc></sitemap></sitemapindex>')
    client = _client({"https://esempio.it/sitemap.xml": index,
                      "https://esempio.it/sitemap-pagine.xml": _page("elenco_sitemap.xml")})
    assert listing_urls("https://esempio.it/", client) == [
        "https://esempio.it/lavora-con-noi/magazziniere", "https://esempio.it/careers/operaio-123",
        "https://esempio.it/offerte/saldatore"]
    assert listing_urls("https://esempio.it/lavora-con-noi", client) == [
        "https://esempio.it/lavora-con-noi/magazziniere"]
    assert listing_urls("https://altro.it/", _client({})) == []


def test_rate_limit_per_domain() -> None:
    now = [100.0]
    slept: list[float] = []

    def sleep(s: float) -> None:
        slept.append(s)
        now[0] += s

    lim = DomainRateLimiter(2.0, clock=lambda: now[0], sleep=sleep)
    lim.wait("https://a.it/1")
    lim.wait("https://b.it/1")
    now[0] += 0.5
    lim.wait("https://a.it/2")
    assert slept == [1.5]
    now[0] += 5
    lim.wait("https://a.it/3")
    assert slept == [1.5]


def test_adapter_reads_configured_page_and_robots_only_informs(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import pytest

    from searchjob.jobs import manual
    from searchjob.jobs.models import ROBOTS, Source
    from searchjob.jobs.sources import SearchQuery, fetch_source, get_adapter

    class _Session:
        def add(self, _obj: object) -> None: ...
        def commit(self) -> None: ...

    monkeypatch.setattr(jsonld, "limiter", DomainRateLimiter(0))
    source = Source(profile_id=__import__("uuid").uuid4(), kind="jsonld", config={"url": URL})
    forbidding = {"https://esempio.it/robots.txt": "User-agent: *\nDisallow: /", URL: _page("annuncio_jsonld.html")}
    jobs = fetch_source(_Session(), source, SearchQuery(), _client(forbidding))  # type: ignore[arg-type]
    assert [j.title for j in jobs] == ["Magazziniere"]  # robots.txt vieta, ma di serie non blocca
    assert source.config[ROBOTS] == {"host": "esempio.it", "allowed": False, "crawl_delay": None}
    manual.set_respect_robots(True)  # l'utente ha acceso «Rispetto di robots.txt»
    with pytest.raises(PermissionError):
        get_adapter("jsonld").fetch(source, SearchQuery(), client=_client(forbidding))


def test_one_odd_item_does_not_break_the_page() -> None:
    """B12: un elemento anomalo si scarta, gli altri annunci della pagina restano."""
    import json as _json

    odd = {"@type": "JobPosting", "title": "Strano", "jobLocation": {"address": {"addressLocality": {"x": 1}}}}
    good = {"@type": "JobPosting", "title": "Magazziniere"}
    html = "".join(f'<script type="application/ld+json">{_json.dumps(n)}</script>' for n in (odd, good))
    assert [j.title for j in extract_jobpostings(html, "https://finta.it/a")] == ["Magazziniere"]
