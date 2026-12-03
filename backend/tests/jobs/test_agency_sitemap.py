"""T9 (spec connettori §2.2): lettore sitemap + JSON-LD delle agenzie. Solo novità (`lastmod` dopo l'ultima visita),
Crawl-delay di robots.txt, filtro per zona dall'indirizzo prima di scaricare, Synergie nel catalogo. Rete finta."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from searchjob.jobs.models import Source
from searchjob.jobs.sources import (
    RawJob,
    SearchQuery,
    agency_jsonld,
    get_adapter,
    jsonld,
)
from searchjob.jobs.sources.jsonld import extract_jobpostings

FIX = Path(__file__).parents[1] / "fixtures" / "agencies"
SYN = "https://www.synergie-italia.it"
SYN_MAP = SYN + "/sitemap-jobs.xml"
TODAY = datetime.now(UTC).date().isoformat()


def _sitemap(*entries: tuple[str, str | None]) -> str:
    """Come la sitemap vera di Synergie: namespace `https://` e `lastmod` facoltativo."""
    body = "".join(f"<url><loc>{u}</loc>{f'<lastmod>{m}</lastmod>' if m else ''}</url>" for u, m in entries)
    return f'<?xml version="1.0"?><urlset xmlns="https://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>'


def _page(title: str) -> str:
    return ('<html><head><script type="application/ld+json">{"@context": "https://schema.org", "@type": "JobPosting", '
            f'"title": "{title}", "hiringOrganization": {{"name": "Agenzia finta"}}}}</script></head></html>')


def _job(slug: str, n: int) -> str:
    return f"{SYN}/candidato/offerte-di-lavoro/{slug}-{n}"


def _client(routes: dict[str, str | int], asked: list[str]) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        asked.append(url)
        value = routes.get(url, 404)
        return httpx.Response(value) if isinstance(value, int) else httpx.Response(200, text=value)
    return httpx.Client(transport=httpx.MockTransport(handler))


def _source(*names: str, **config: object) -> Source:
    return Source(profile_id=uuid.uuid4(), kind="agency", name="Agenzie", config={"agenzie": list(names), **config})


@pytest.fixture
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Limitatore senza attese vere: ogni attesa richiesta finisce nell'elenco."""
    recorded: list[float] = []
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0, clock=lambda: 0.0, sleep=recorded.append))
    return recorded


Fetch = Callable[..., tuple[list[RawJob], list[str], Source]]


@pytest.fixture
def fetch(waits: list[float]) -> Fetch:
    def run(routes: dict[str, str | int], source: Source, query: SearchQuery | None = None):  # type: ignore[no-untyped-def]
        asked: list[str] = []
        with _client(routes, asked) as client:
            jobs = get_adapter("agency").fetch(source, query or SearchQuery(), client=client)
        return jobs, asked, source
    return run


def test_synergie_in_catalog_and_read_from_its_sitemap(fetch: Fetch) -> None:
    assert agency_jsonld.agencies()["synergie"]["nome"] == "Synergie"
    url = _job("saldatoretrice-tig", 900001)
    [job], _, _ = fetch({SYN_MAP: _sitemap((url, "2026-12-02")), url: (FIX / "synergie.html").read_text("utf-8")},
                        _source("synergie"), SearchQuery(roles=["saldatore"]))
    assert job.title == "Saldatore/trice TIG" and job.company == "Synergie Italia Spa"
    assert (job.salary_min, job.salary_max, job.salary_unit) == (1600, 2000, "mese")
    assert job.source_kind == "agency"


def test_only_pages_newer_than_last_visit_newest_first(fetch: Fetch) -> None:
    old, new, undated, newest = (_job("operaio", n) for n in (1, 2, 3, 4))
    routes: dict[str, str | int] = {SYN_MAP: _sitemap((old, "2026-11-20"), (new, "2026-12-01T08:00:00Z"), (undated, None),
                                                     (newest, "2026-12-02"))}
    routes |= {u: _page(f"Operaio {i}") for i, u in enumerate((old, new, undated, newest))}
    _, asked, source = fetch(routes, _source("synergie", ultime_visite={"synergie": "2026-12-01"}))
    pages = [u for u in asked if "/offerte-di-lavoro/" in u]
    assert pages == [newest, new, undated]  # la vecchia non si scarica; le più recenti per prime
    assert source.config["ultime_visite"] == {"synergie": TODAY}


def test_visit_date_waits_when_pages_are_left_or_broken(fetch: Fetch, monkeypatch: pytest.MonkeyPatch) -> None:
    a, b = _job("operaio", 1), _job("operaio", 2)
    routes: dict[str, str | int] = {SYN_MAP: _sitemap((a, "2026-12-02"), (b, "2026-12-01")), a: _page("A"), b: _page("B")}
    monkeypatch.setattr(agency_jsonld, "MAX_PER_AGENCY", 1)
    _, asked, source = fetch(routes, _source("synergie"))
    assert b not in asked and "ultime_visite" not in source.config  # una pagina rimasta: la data non avanza
    _, asked, source = fetch(routes, source)
    assert b in asked and source.config["ultime_visite"] == {"synergie": TODAY}  # la seconda volta tocca a lei

    _, _, broken = fetch({SYN_MAP: _sitemap((a, "2026-12-02")), a: 500}, _source("synergie"))
    assert "ultime_visite" not in broken.config  # pagina rotta: si riprova alla prossima ricerca


def test_crawl_delay_of_robots_is_respected_within_a_time_budget(fetch: Fetch, waits: list[float]) -> None:
    jobs = [_job("operaio", n) for n in range(1, 6)]
    routes: dict[str, str | int] = {SYN + "/robots.txt": "User-agent: *\nCrawl-delay: 30\n",
                                    SYN_MAP: _sitemap(*((u, "2026-12-02") for u in jobs))}
    routes |= {u: _page("Operaio") for u in jobs}
    _, asked, source = fetch(routes, _source("synergie"))
    assert waits and min(waits) >= 30  # ogni richiesta allo stesso sito aspetta il Crawl-delay
    assert len([u for u in asked if "/offerte-di-lavoro/" in u]) == agency_jsonld.CRAWL_BUDGET_S // 30
    assert "ultime_visite" not in source.config


def test_crawl_delay_from_the_catalog_when_robots_has_none(fetch: Fetch, waits: list[float],
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = {**agency_jsonld.agencies()["synergie"], "crawl_delay": 12}
    monkeypatch.setattr(agency_jsonld, "agencies", lambda: {"synergie": cfg})
    url = _job("operaio", 1)
    fetch({SYN_MAP: _sitemap((url, None)), url: _page("Operaio")}, _source("synergie"))
    assert waits and min(waits) >= 12


GIGROUP = "https://www.gigroup.it/offerte-lavoro-dettaglio/"
RANDSTAD = "https://www.randstad.it/offerte-lavoro/"
ADECCO = "https://www.adecco.com/it-it/cerca-lavoro/"
ZONE_ROUTES: dict[str, str | int] = {
    "https://www.gigroup.it/offerte-sitemap.xml": _sitemap(*((GIGROUP + s, None) for s in (
        "dalmine-bergamo-addetto-magazzino/1/", "palermo-addetto-magazzino/2/", "reggio-emilia-addetto-magazzino/3/",
        "castel-maggiore-bologna-addetto-magazzino/4/"))),
    "https://www.randstad.it/sitemap.xml": _sitemap((RANDSTAD + "addetto-magazzino-mfnb_dalmine_ab12/", None),
                                                    (RANDSTAD + "addetto-magazzino-mfnb_torino_cd34/", None)),
    "https://www.adecco.com/sitemap-jobs-italy-it.xml": _sitemap((ADECCO + "addetto-magazzino-telgate-bergamo/x1", None),
                                                                 (ADECCO + "addetto-magazzino-catania-catania/x2", None),
                                                                 (ADECCO + "addetto-magazzino-lesmo-monza-e-brianza/x3", None)),
}


def _detail_pages(asked: list[str]) -> set[str]:
    return {u for u in asked if u.startswith((GIGROUP, RANDSTAD, ADECCO))}


def test_zone_filter_on_the_address_before_download(fetch: Fetch) -> None:
    query = SearchQuery(roles=["addetto magazzino"], zone="Bergamo", radius_km=20)
    _, asked, _ = fetch(ZONE_ROUTES, _source("gigroup", "randstad", "adecco"), query)
    assert _detail_pages(asked) == {
        GIGROUP + "dalmine-bergamo-addetto-magazzino/1/",
        GIGROUP + "reggio-emilia-addetto-magazzino/3/",  # luogo non riconosciuto: si scarica, non si perde
        RANDSTAD + "addetto-magazzino-mfnb_dalmine_ab12/",
        ADECCO + "addetto-magazzino-telgate-bergamo/x1",  # provincia di Bergamo
        ADECCO + "addetto-magazzino-lesmo-monza-e-brianza/x3",  # provincia di più parole: tenuta
    }


@pytest.mark.parametrize("query", [SearchQuery(zone="Bergamo"), SearchQuery(zone="Lombardia", radius_km=20),
                                   SearchQuery(radius_km=20), SearchQuery(zone="", radius_km=None)])
def test_zone_filter_off_without_radius_or_known_place(fetch: Fetch, query: SearchQuery) -> None:
    _, asked, _ = fetch(ZONE_ROUTES, _source("gigroup", "randstad", "adecco"), query)
    assert len(_detail_pages(asked)) == 9  # campi vuoti o zona non comunale: nessun annuncio scartato


def test_relative_url_in_jsonld_is_made_absolute() -> None:
    html = ('<script type="application/ld+json">{"@type": "JobPosting", "title": "Magazziniere", '
            '"url": "/offerta-di-lavoro-a-bergamo/7.html"}</script>')
    [job] = extract_jobpostings(html, "https://www.sitofinto.it/offerta-di-lavoro-a-bergamo/7.html")
    assert job.url == job.apply_url == "https://www.sitofinto.it/offerta-di-lavoro-a-bergamo/7.html"


def test_openjobmetis_stays_on_email_alerts() -> None:
    """Riverificato il 03/12/2026: robots.txt e sitemap rispondono con la pagina di Imperva/Incapsula."""
    assert agency_jsonld.agencies()["openjobmetis"].get("solo_email") is True
