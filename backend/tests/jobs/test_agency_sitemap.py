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
    url_place,
)
from searchjob.jobs.sources.jsonld import extract_jobpostings

FIX = Path(__file__).parents[1] / "fixtures" / "agencies"
SYN = "https://www.synergie-italia.it"
SYN_MAP = SYN + "/sitemap-jobs.xml"
def _today() -> str:
    return datetime.now(UTC).date().isoformat()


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


def _since(day: str, query: SearchQuery | None = None) -> dict[str, dict[str, str]]:
    """`ultime_visite` di Synergie come la scrive l'adattatore: data e firma dei filtri della ricerca."""
    return {"synergie": {"data": day, "filtri": agency_jsonld.filters_key(query or SearchQuery())}}


def _source(*names: str, **config: object) -> Source:
    return Source(profile_id=uuid.uuid4(), kind="agency", name="Agenzie", config={"agenzie": list(names), **config})


@pytest.fixture
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Limitatore senza attese vere: ogni attesa finisce nell'elenco e fa avanzare un orologio finto."""
    recorded: list[float] = []
    now = [0.0]

    def sleep(seconds: float) -> None:
        recorded.append(seconds)
        now[0] += seconds

    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0, clock=lambda: now[0], sleep=sleep))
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
    _, asked, source = fetch(routes, _source("synergie", ultime_visite=_since("2026-12-01")))
    pages = [u for u in asked if "/offerte-di-lavoro/" in u]
    assert pages == [newest, new, undated]  # la vecchia non si scarica; le più recenti per prime
    assert source.config["ultime_visite"] == _since(_today())


def test_visit_date_waits_when_pages_are_left_or_broken(fetch: Fetch, monkeypatch: pytest.MonkeyPatch) -> None:
    a, b = _job("operaio", 1), _job("operaio", 2)
    routes: dict[str, str | int] = {SYN_MAP: _sitemap((a, "2026-12-02"), (b, "2026-12-01")), a: _page("A"), b: _page("B")}
    monkeypatch.setattr(agency_jsonld, "MAX_PER_AGENCY", 1)
    _, asked, source = fetch(routes, _source("synergie"))
    assert b not in asked and "ultime_visite" not in source.config  # una pagina rimasta: la data non avanza
    _, asked, source = fetch(routes, source)
    assert b in asked and source.config["ultime_visite"] == _since(_today())  # la seconda volta tocca a lei

    _, _, broken = fetch({SYN_MAP: _sitemap((a, "2026-12-02")), a: 500}, _source("synergie"))
    assert "ultime_visite" not in broken.config  # pagina rotta: si riprova alla prossima ricerca


def test_crawl_delay_of_robots_is_respected_within_a_time_budget(fetch: Fetch, waits: list[float]) -> None:
    jobs = [_job("operaio", n) for n in range(1, 6)]
    routes: dict[str, str | int] = {SYN + "/robots.txt": "User-agent: *\nCrawl-delay: 30\n",
                                    SYN_MAP: _sitemap(*((u, "2026-12-02") for u in jobs))}
    routes |= {u: _page("Operaio") for u in jobs}
    _, asked, source = fetch(routes, _source("synergie"))
    assert waits and min(waits) >= 30  # ogni richiesta allo stesso sito aspetta il Crawl-delay
    assert sum(waits) <= agency_jsonld.CRAWL_BUDGET_S  # anche l'attesa della sitemap sta nel budget
    assert len([u for u in asked if "/offerte-di-lavoro/" in u]) == 1  # 30 s sitemap + 30 s una pagina
    assert "ultime_visite" not in source.config


def _index(*maps: str) -> str:
    body = "".join(f"<sitemap><loc>{u}</loc></sitemap>" for u in maps)
    return f'<?xml version="1.0"?><sitemapindex xmlns="https://www.sitemaps.org/schemas/sitemap/0.9">{body}</sitemapindex>'


def test_sitemap_index_waits_count_in_the_budget(fetch: Fetch, waits: list[float]) -> None:
    maps = [f"{SYN}/sitemap-jobs-{n}.xml" for n in range(20)]
    routes: dict[str, str | int] = {SYN + "/robots.txt": "User-agent: *\nCrawl-delay: 15\n", SYN_MAP: _index(*maps)}
    routes |= {m: _sitemap((_job("operaio", n), "2026-12-02")) for n, m in enumerate(maps)}
    routes |= {_job("operaio", n): _page("Operaio") for n in range(20)}
    _, asked, source = fetch(routes, _source("synergie"))
    assert sum(waits) <= agency_jsonld.CRAWL_BUDGET_S  # 20 sottomappe da 15 s non stanno in 60 s
    assert any("/offerte-di-lavoro/" in u for u in asked)  # almeno una pagina resta nel budget
    assert "ultime_visite" not in source.config  # sottomappe non lette: si riprova


def test_agency_with_crawl_delay_beyond_budget_is_skipped_and_logged(fetch: Fetch, waits: list[float],
                                                                     caplog: pytest.LogCaptureFixture) -> None:
    url = _job("operaio", 1)
    routes: dict[str, str | int] = {SYN + "/robots.txt": "User-agent: *\nCrawl-delay: 3600\n",
                                    SYN_MAP: _sitemap((url, "2026-12-02")), url: _page("Operaio")}
    with caplog.at_level("WARNING"):
        jobs, asked, source = fetch(routes, _source("synergie"))
    assert jobs == [] and sum(waits) == 0 and asked == [SYN + "/robots.txt"]
    assert "Synergie" in caplog.text and "3600" in caplog.text
    assert "ultime_visite" not in source.config


def test_broken_submap_keeps_the_visit_date_back(fetch: Fetch) -> None:
    good, bad = f"{SYN}/sitemap-jobs-1.xml", f"{SYN}/sitemap-jobs-2.xml"
    url = _job("operaio", 1)
    for broken in (503, "<urlset><url><loc>rotto"):
        _, _, source = fetch({SYN_MAP: _index(good, bad), good: _sitemap((url, "2026-12-02")), bad: broken,
                              url: _page("Operaio")}, _source("synergie"))
        assert "ultime_visite" not in source.config  # sottomappa non letta: le sue pagine si cercano di nuovo


def test_dead_page_counts_as_read(fetch: Fetch) -> None:
    dead, alive = _job("operaio", 1), _job("operaio", 2)
    for status in (404, 410):
        _, _, source = fetch({SYN_MAP: _sitemap((dead, "2026-12-02"), (alive, "2026-12-01")), dead: status,
                              alive: _page("Operaio")}, _source("synergie"))
        assert dead in source.config["visti"]  # annuncio tolto: non occupa un posto a ogni giro
        assert source.config["ultime_visite"] == _since(_today())


def test_visit_date_applies_only_to_the_same_filters(fetch: Fetch) -> None:
    cook, old = _job("cuoco", 1), _job("cuoco", 2)
    routes: dict[str, str | int] = {SYN_MAP: _sitemap((cook, _today()), (old, "2026-11-20")), cook: _page("Cuoco"),
                                    old: _page("Cuoco")}
    _, asked, source = fetch(routes, _source("synergie"), SearchQuery(roles=["magazziniere"]))
    assert not any("/offerte-di-lavoro/" in u for u in asked) and "ultime_visite" in source.config
    _, asked, _ = fetch(routes, source, SearchQuery(roles=["cuoco"]))
    assert old in asked  # mansione nuova: le pagine scartate prima si leggono
    key = agency_jsonld.filters_key
    base = SearchQuery(roles=["Cuoco ", "aiuto cuoco"], zone="Bergamo", radius_km=20)
    assert key(base) == key(SearchQuery(roles=["aiuto cuoco", "cuoco"], zone=" bergamo", radius_km=20))
    assert key(base) != key(base.model_copy(update={"zone": "Brescia"}))  # zona o raggio cambiati: la data non vale
    assert key(base) != key(base.model_copy(update={"radius_km": 50}))
    _, asked, _ = fetch(routes, _source("synergie", ultime_visite={"synergie": "2026-12-01"}), SearchQuery())
    assert old in asked  # data del vecchio formato, senza filtri: non vale


def test_lastmod_with_offset_is_compared_in_utc(fetch: Fetch) -> None:
    late = _job("operaio", 1)  # 30/11 alle 23:30 a New York = 1/12 in UTC
    routes: dict[str, str | int] = {SYN_MAP: _sitemap((late, "2026-11-30T23:30:00-05:00")), late: _page("Operaio")}
    _, asked, _ = fetch(routes, _source("synergie", ultime_visite=_since("2026-12-01")))
    assert late in asked


def test_time_budget_holds_without_crawl_delay(fetch: Fetch, waits: list[float]) -> None:
    jsonld.limiter.interval = 2  # ritmo normale: 1 index + 20 sottomappe + 15 pagine sarebbero 72 s
    maps = [f"{SYN}/sitemap-jobs-{n}.xml" for n in range(20)]
    routes: dict[str, str | int] = {SYN_MAP: _index(*maps)}
    routes |= {m: _sitemap(*((_job("operaio", n * 10 + k), "2026-12-02") for k in range(2))) for n, m in enumerate(maps)}
    routes |= {_job("operaio", n): _page("Operaio") for n in range(200)}
    _, asked, source = fetch(routes, _source("synergie"))
    assert sum(waits) <= agency_jsonld.CRAWL_BUDGET_S
    assert any("/offerte-di-lavoro/" in u for u in asked) and "ultime_visite" not in source.config


def test_time_budget_holds_for_an_agency_just_visited(fetch: Fetch, waits: list[float]) -> None:
    jobs = [_job("operaio", n) for n in range(1, 4)]
    routes: dict[str, str | int] = {SYN + "/robots.txt": "User-agent: *\nCrawl-delay: 30\n",
                                    SYN_MAP: _sitemap(*((u, "2026-12-02") for u in jobs))}
    routes |= {u: _page("Operaio") for u in jobs}
    fetch(routes, _source("synergie"))
    before = len(waits)
    fetch(routes, _source("synergie"))  # il limitatore ricorda l'ultima richiesta: anche robots.txt aspetta
    assert sum(waits[before:]) <= agency_jsonld.CRAWL_BUDGET_S


def test_sitemap_index_lastmod_skips_old_submaps_and_reads_newest_first(fetch: Fetch) -> None:
    old, new, newer = (f"{SYN}/sitemap-jobs-{n}.xml" for n in (1, 2, 3))
    index = ('<?xml version="1.0"?><sitemapindex xmlns="https://www.sitemaps.org/schemas/sitemap/0.9">'
             f"<sitemap><loc>{old}</loc><lastmod>2026-11-01</lastmod></sitemap>"
             f"<sitemap><loc>{new}</loc><lastmod>2026-12-02</lastmod></sitemap>"
             f"<sitemap><loc>{newer}</loc><lastmod>2026-12-03T08:00:00+01:00</lastmod></sitemap></sitemapindex>")
    routes: dict[str, str | int] = {SYN_MAP: index, new: _sitemap(), newer: _sitemap()}
    _, asked, source = fetch(routes, _source("synergie", ultime_visite=_since("2026-12-01")))
    assert [u for u in asked if "sitemap-jobs-" in u] == [newer, new]  # la vecchia non si scarica
    assert source.config["ultime_visite"] == _since(_today())  # e conta come letta


def test_absurd_lastmod_does_not_stop_the_source(fetch: Fetch) -> None:
    url = _job("operaio", 1)
    routes: dict[str, str | int] = {SYN_MAP: _sitemap((url, "0001-01-01T00:00:00+05:00")), url: _page("Operaio")}
    jobs, _, _ = fetch(routes, _source("synergie", ultime_visite=_since("2026-12-01")))
    assert jobs == []  # data prima del 2026-12-01: pagina non nuova, nessun errore


def test_unexpected_error_skips_only_that_agency(fetch: Fetch, monkeypatch: pytest.MonkeyPatch,
                                                 caplog: pytest.LogCaptureFixture) -> None:
    other = "https://www.altrafinta.it"
    cfg = agency_jsonld.agencies()["synergie"]
    monkeypatch.setattr(agency_jsonld, "agencies", lambda: {
        "synergie": cfg, "altra": {**cfg, "nome": "Altra", "sitemap": other + "/sitemap-jobs.xml"}})

    def broken(url: str, *args: object) -> bool:
        if "synergie" in url:
            raise RuntimeError("dato del sito inatteso")
        return False

    monkeypatch.setattr(url_place, "too_far", broken)
    a, b = _job("operaio", 1), other + "/candidato/offerte-di-lavoro/operaio-2"
    routes: dict[str, str | int] = {SYN_MAP: _sitemap((a, None)), other + "/sitemap-jobs.xml": _sitemap((b, None)),
                                    a: _page("A"), b: _page("B")}
    with caplog.at_level("WARNING"):
        jobs, _, _ = fetch(routes, _source("synergie", "altra"))
    assert [j.title for j in jobs] == ["B"] and "Synergie" in caplog.text


def test_agency_skipped_for_budget_does_not_hide_network_down(monkeypatch: pytest.MonkeyPatch,
                                                              waits: list[float]) -> None:
    cfg = agency_jsonld.agencies()["synergie"]
    monkeypatch.setattr(agency_jsonld, "agencies", lambda: {
        "lenta": {**cfg, "crawl_delay": 3600}, "altra": {**cfg, "sitemap": "https://www.altrafinta.it/sitemap.xml"}})

    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("rete giù", request=request)

    with httpx.Client(transport=httpx.MockTransport(down)) as client, pytest.raises(httpx.ConnectError):
        get_adapter("agency").fetch(_source("lenta", "altra"), SearchQuery(), client=client)


def test_newest_first_compares_lastmod_in_utc(fetch: Fetch) -> None:
    west, utc = _job("operaio", 1), _job("operaio", 2)  # 1/12 20:00 a Los Angeles = 2/12 04:00 UTC
    routes: dict[str, str | int] = {SYN_MAP: _sitemap((utc, "2026-12-01T22:00:00Z"), (west, "2026-12-01T20:00:00-08:00")),
                                    west: _page("W"), utc: _page("U")}
    _, asked, _ = fetch(routes, _source("synergie"))
    assert [u for u in asked if "/offerte-di-lavoro/" in u] == [west, utc]


def test_jsonld_url_with_other_scheme_is_dropped() -> None:
    html = ('<script type="application/ld+json">{"@type": "JobPosting", "title": "Magazziniere", '
            '"url": "javascript:alert(1)"}</script>')
    [job] = extract_jobpostings(html, "https://www.sitofinto.it/annuncio/7")
    assert job.url is None and job.apply_url == "https://www.sitofinto.it/annuncio/7"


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


def test_redirect_hop_beyond_the_budget_is_left_for_the_next_round(waits: list[float]) -> None:
    """Revisione PR #42: un salto verso un altro host costa robots.txt e attesa; se non ci sta, la pagina resta."""
    cdn = "https://cdn.altrohost.it"
    jobs = [_job("operaio", n) for n in range(1, 3)]
    jsonld.limiter.slow_down(cdn + "/", 50)
    jsonld.limiter.wait(cdn + "/riscaldamento")  # usato appena prima: il prossimo accesso tra 50 s
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        asked.append(url)
        if url == SYN_MAP:
            return httpx.Response(200, text=_sitemap(*((u, "2026-12-02") for u in jobs)))
        if url in jobs:
            return httpx.Response(301, headers={"location": cdn + "/annuncio-" + url.rsplit("-", 1)[1]})
        if url.startswith(cdn) and not url.endswith("/robots.txt"):
            return httpx.Response(200, text=_page("Operaio"))
        return httpx.Response(200, text="") if url.endswith("/robots.txt") else httpx.Response(404)

    source = _source("synergie")
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        get_adapter("agency").fetch(source, SearchQuery(), client=client)
    assert sum(waits) <= agency_jsonld.CRAWL_BUDGET_S
    assert not any(u.startswith(cdn + "/annuncio") for u in asked)
    assert "ultime_visite" not in source.config  # pagine rimaste: si riprova al giro dopo


def test_openjobmetis_stays_on_email_alerts() -> None:
    """Riverificato il 03/12/2026: robots.txt e sitemap rispondono con la pagina di Imperva/Incapsula."""
    assert agency_jsonld.agencies()["openjobmetis"].get("solo_email") is True
