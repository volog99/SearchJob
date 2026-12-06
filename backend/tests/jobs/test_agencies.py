import uuid
from pathlib import Path

import httpx
import pytest

from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, get_adapter, jsonld
from searchjob.jobs.sources.agency_jsonld import agencies, forbidden
from searchjob.jobs.sources.jsonld import extract_jobpostings, strip_json_comments

FIX = Path(__file__).parents[1] / "fixtures" / "agencies"


def _page(name: str) -> str:
    return (FIX / f"{name}.html").read_text(encoding="utf-8")


def _sitemap(*urls: str, index: bool = False) -> str:
    tag, item = ("sitemapindex", "sitemap") if index else ("urlset", "url")
    body = "".join(f"<{item}><loc>{u}</loc></{item}>" for u in urls)
    return f'<?xml version="1.0"?><{tag} xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</{tag}>'


RANDSTAD_JOB = "https://www.randstad.it/offerte-lavoro/operaio-assemblatore-elettromeccanico-fmnb_gessate_ec45/"
ROUTES = {
    "https://www.randstad.it/sitemap.xml": _sitemap("https://www.randstad.it/sitemaps/jobs/it/sitemap-jobdetails.xml",
                                                    "https://www.randstad.it/sitemaps/pagine.xml", index=True),
    "https://www.randstad.it/sitemaps/jobs/it/sitemap-jobdetails.xml": _sitemap(
        RANDSTAD_JOB, "https://www.randstad.it/job-redirect/operaio-123/"),
    RANDSTAD_JOB: _page("randstad"),
    "https://www.gigroup.it/offerte-sitemap.xml": _sitemap(
        "https://www.gigroup.it/offerte-lavoro-dettaglio/alessandria-addetto-magazzino/1329609/",
        "https://www.gigroup.it/offerte-lavoro-dettaglio/roma-mandatario-siae/1398859/",
        "https://www.gigroup.it/offerte-lavoro-dettaglio/bergamo-addetto-magazzino/77/?vt=2"),
    "https://www.gigroup.it/offerte-lavoro-dettaglio/alessandria-addetto-magazzino/1329609/": _page("gigroup"),
    "https://www.manpower.it/sitemap/italy/it-manpower/sitemap_job-offer.xml": _sitemap(
        "https://www.manpower.it/it-it/annuncio-lavoro/operaio/1", "https://www.manpower.it/en/job/operaio/2",
        "https://www.manpower.it/candidate/operaio/3"),
    "https://www.umana.it/jobs-sitemap.xml": _sitemap(
        "https://www.umana.it/per-le-persone/offerte-di-lavoro/operaio-di-produzione/316366/"),
    "https://www.umana.it/per-le-persone/offerte-di-lavoro/operaio-di-produzione/316366/": _page("umana"),
}


@pytest.fixture
def asked() -> list[str]:
    return []


@pytest.fixture
def client(asked: list[str]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        asked.append(url)
        return httpx.Response(200, text=ROUTES[url]) if url in ROUTES else httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture(autouse=True)
def _fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))


def _source(*names: str) -> Source:
    return Source(profile_id=uuid.uuid4(), kind="agency", name="Agenzie", config={"agenzie": list(names)})


def test_jsonld_with_and_without_base_salary(client: httpx.Client) -> None:
    jobs = get_adapter("agency").fetch(_source("randstad", "gigroup"), SearchQuery(roles=["operaio", "magazzino"]),
                                       client=client)
    by_company = {j.company: j for j in jobs}
    randstad = by_company["Randstad"]
    assert randstad.salary_min == 28000 and randstad.salary_unit == "ral"
    gigroup = next(j for j in jobs if "Gi Group" in (j.company or ""))
    assert gigroup.salary_min is None and gigroup.title


def test_role_filter_on_url_before_download(client: httpx.Client, asked: list[str]) -> None:
    get_adapter("agency").fetch(_source("gigroup"), SearchQuery(roles=["magazziniere", "addetto magazzino"]),
                                client=client)
    assert not any("mandatario-siae" in u for u in asked)  # scartato dall'indirizzo, mai scaricato


def test_commented_jsonld_umana(client: httpx.Client) -> None:
    [job] = get_adapter("agency").fetch(_source("umana"), SearchQuery(), client=client)
    assert job.title == "OPERAIO DI PRODUZIONE" and job.posted_at == "2026-11-06"


def test_strip_comments_keeps_urls_in_strings() -> None:
    text = '{"a": "https://x.it//b", // nota\n  //"c": 1,\n "d": "x // y"}'
    assert strip_json_comments(text) == '{"a": "https://x.it//b", \n  \n "d": "x // y"}'
    assert extract_jobpostings(_page("umana"), "https://www.umana.it/")


def test_robots_paths_are_read_unless_the_user_switches_robots_on(client: httpx.Client, asked: list[str]) -> None:
    get_adapter("agency").fetch(_source("gigroup"), SearchQuery(), client=client)
    assert any("vt=2" in u for u in asked)  # robots.txt è solo informazione (decisione del capo, 06/12/2026)


@pytest.mark.usefixtures("robots_on")
def test_forbidden_paths_never_requested(client: httpx.Client, asked: list[str]) -> None:
    get_adapter("agency").fetch(_source("randstad", "manpower", "gigroup"), SearchQuery(), client=client)
    assert not any("vt=2" in u for u in asked)  # percorso da annuncio ma vietato da robots (con «*»)
    assert not any("/job-redirect/" in u for u in asked)
    assert not any(p in u for u in asked for p in ("/it-it/", "/en/", "/candidate/"))
    assert not any("pagine.xml" in u for u in asked)  # solo le sottomappe degli annunci


def test_rate_limiter_used(client: httpx.Client, monkeypatch: pytest.MonkeyPatch) -> None:
    waits: list[float] = []
    clock = iter(range(100))
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(2.0, clock=lambda: next(clock) * 0.0,
                                                                     sleep=waits.append))
    get_adapter("agency").fetch(_source("randstad"), SearchQuery(), client=client)
    assert waits  # più richieste allo stesso dominio: il limitatore fa aspettare


def test_openjobmetis_email_only() -> None:
    data = agencies()
    assert data["openjobmetis"]["solo_email"] is True
    assert {"randstad", "gigroup", "manpower", "adecco", "umana"} <= {k for k, v in data.items()
                                                                       if not v.get("solo_email")}


def test_forbidden_patterns() -> None:
    assert forbidden("https://www.randstad.it/offerte-lavoro/operaio/km-10", ["/offerte-lavoro/*/km-*"])
    assert forbidden("https://www.manpower.it/it-it/annuncio/1", ["/it-it*"])
    assert not forbidden("https://www.manpower.it/it/annuncio-lavoro/1", ["/it-it*", "/en*"])
    assert forbidden("https://www.gigroup.it/x/?offerta=3", ["*offerta=*"])
