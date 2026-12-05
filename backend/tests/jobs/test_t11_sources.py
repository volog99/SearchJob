"""T11: siti di selezione nuovi (Ashby, Recruitee, Teamtailor, Workable, Breezy, BambooHR, Pinpoint, Manatal) e fonti
da remoto (Jobicy, Himalayas, We Work Remotely, HN «Who is hiring»). Fixture con dati finti, nessuna rete."""

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from searchjob.jobs.models import Source
from searchjob.jobs.sources import (
    DEFAULT_SOURCES,
    SearchQuery,
    get_adapter,
    normalize,
    validate_source_config,
)
from searchjob.jobs.sources.ats.detect import detect_ats

FIX = Path(__file__).parents[1] / "fixtures"
NEW_REMOTE = ("jobicy", "himalayas", "weworkremotely", "hn_hiring")


def _client(routes: dict[str, str], seen: list[str] | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if seen is not None:
            seen.append(url)
        match = max((p for p in routes if url.startswith(p)), key=len, default=None)
        return httpx.Response(200, text=(FIX / routes[match]).read_text(encoding="utf-8")) if match else httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(handler))


def _ats(url: str, routes: dict[str, str], query: SearchQuery | None = None) -> list:  # type: ignore[type-arg]
    source = Source(profile_id=uuid.uuid4(), kind="ats", config={"url": url})
    return get_adapter("ats").fetch(source, query or SearchQuery(), client=_client(routes))


def _remote(kind: str, routes: dict[str, str], config: dict | None = None,  # type: ignore[type-arg]
            query: SearchQuery | None = None, seen: list[str] | None = None) -> tuple[Source, list]:  # type: ignore[type-arg]
    source = Source(profile_id=uuid.uuid4(), kind=kind, config=config or {})
    return source, get_adapter(kind).fetch(source, query or SearchQuery(), client=_client(routes, seen))


def test_detect_new_vendors() -> None:
    assert detect_ats("https://jobs.ashbyhq.com/acmefinta/0a00-1") == ("ashby", "acmefinta")
    assert detect_ats("https://acmefinta.recruitee.com/o/magazziniere") == ("recruitee", "acmefinta")
    assert detect_ats("https://acmefinta.teamtailor.com/jobs") == ("teamtailor", "acmefinta")
    assert detect_ats("https://apply.workable.com/acmefinta/") == ("workable", "acmefinta")
    assert detect_ats("https://acmefinta.breezy.hr/") == ("breezy", "acmefinta")
    assert detect_ats("https://acmefinta.bamboohr.com/careers") == ("bamboohr", "acmefinta")
    assert detect_ats("https://acmefinta.pinpointhq.com/en/postings") == ("pinpoint", "acmefinta")
    assert detect_ats("https://www.careers-page.com/acmefinta") == ("manatal", "acmefinta")
    # pagine della piattaforma, non di un'azienda
    for url in ("https://apply.workable.com/j/AB12CD34", "https://www.recruitee.com/", "https://www.bamboohr.com/",
                "https://www.teamtailor.com/", "https://jobs.ashbyhq.com/", "https://www.careers-page.com/"):
        assert detect_ats(url) is None, url


def test_only_manatal_accepts_a_leading_hyphen() -> None:
    assert detect_ats("https://www.careers-page.com/-acme-finta") == ("manatal", "-acme-finta")
    for url in ("https://www.careers-page.com/-", "https://www.careers-page.com/--x",
                "https://jobs.ashbyhq.com/-acmefinta", "https://apply.workable.com/-acmefinta"):
        assert detect_ats(url) is None, url


def test_new_vendor_tenants_pass_validation() -> None:
    for url in ("https://jobs.ashbyhq.com/acmefinta", "https://acmefinta.recruitee.com/",
                "https://acmefinta.teamtailor.com/jobs", "https://apply.workable.com/acmefinta/",
                "https://acmefinta.breezy.hr/", "https://acmefinta.bamboohr.com/careers",
                "https://acmefinta.pinpointhq.com/", "https://www.careers-page.com/acmefinta"):
        config = validate_source_config("ats", {"url": url})
        assert config["tenant"] == "acmefinta", url
    config = validate_source_config("ats", {"url": "https://www.careers-page.com/-acme-finta"})
    assert config["tenant"] == "-acme-finta"


def test_ashby_keeps_eur_salary_as_ral_and_skips_unlisted() -> None:
    jobs = _ats("https://jobs.ashbyhq.com/acmefinta",
                {"https://api.ashbyhq.com/posting-api/job-board/acmefinta": "ats/ashby.json"})
    assert [j.title for j in jobs] == ["Magazziniere", "Data engineer"]
    first, second = jobs
    assert (first.salary_min, first.salary_max, first.salary_unit) == (28000, 32000, "ral")
    assert first.location == "Bergamo, Italia, Brescia" and first.contract == "FullTime"
    assert first.external_id == "ashby:acmefinta:0a000000-0000-4000-8000-000000000001"
    assert first.apply_url and first.apply_url.endswith("/application") and first.company == "acmefinta"
    # dollari: niente numeri presi per RAL, solo il testo nei metadati
    assert second.salary_min is None and second.salary_text is None and second.raw["stipendio"] == "$90K – $120K"
    assert normalize(second).salary_min is None


def test_recruitee_maps_offers_without_mailbox() -> None:
    first, second = _ats("https://acmefinta.recruitee.com/",
                         {"https://acmefinta.recruitee.com/api/offers": "ats/recruitee.json"})
    assert (first.title, first.location, first.company) == ("Magazziniere", "Bergamo, Italia", "Acme Finta")
    assert first.description == "Gestione del magazzino. Patentino del muletto."
    assert (first.salary_min, first.salary_max, first.salary_unit) == (26000, 30000, "ral")
    assert first.posted_at == "2026-11-01T09:00:00+00:00" and first.apply_url.endswith("/c/new")
    assert first.apply_email is None and "finto@esempio.it" not in str(first.model_dump())
    assert second.location == "Da remoto" and second.salary_min is None and second.posted_at is None


def test_teamtailor_reads_rss() -> None:
    first, second = _ats("https://acmefinta.teamtailor.com/jobs",
                         {"https://acmefinta.teamtailor.com/jobs.rss": "ats/teamtailor.rss"})
    assert (first.title, first.location, first.description) == ("Magazziniere", "Bergamo, Italia",
                                                                "Gestione del magazzino.")
    assert first.posted_at == "2026-11-02T10:00:00+01:00"
    assert first.external_id == "teamtailor:acmefinta:00000000-0000-4000-8000-00000000a001"
    assert second.location == "Da remoto" and second.url == "https://acmefinta.teamtailor.com/jobs/1002-sviluppatore-web"


def test_workable_maps_jobs() -> None:
    first, second = _ats("https://apply.workable.com/acmefinta/",
                         {"https://apply.workable.com/api/v1/widget/accounts/acmefinta": "ats/workable.json"})
    assert (first.title, first.location, first.contract) == ("Magazziniere", "Milano, Lombardia, Italy", "Full-time")
    assert first.apply_url == "https://apply.workable.com/j/AB12CD34/apply" and first.posted_at == "2026-11-01"
    assert first.external_id == "workable:acmefinta:AB12CD34" and first.company == "Acme Finta"
    assert second.location == "Da remoto" and second.contract is None and second.apply_url == second.url


def test_breezy_salary_text_only_in_euro() -> None:
    first, second = _ats("https://acmefinta.breezy.hr/", {"https://acmefinta.breezy.hr/json": "ats/breezy.json"})
    assert (first.title, first.location, first.contract, first.company) == ("Magazziniere", "Bergamo, IT", "Full-Time",
                                                                            "Acme Finta")
    assert normalize(first).salary_min == 26000 and normalize(first).salary_unit == "ral"
    assert second.salary_text is None and second.raw["stipendio"] == "$90,000 - $120,000"
    assert second.location == "Da remoto" and second.company == "acmefinta"


def test_bamboohr_builds_job_links() -> None:
    first, second = _ats("https://acmefinta.bamboohr.com/careers",
                         {"https://acmefinta.bamboohr.com/careers/list": "ats/bamboohr.json"})
    assert (first.title, first.location, first.contract) == ("Magazziniere", "Bergamo, Lombardia, Italy", "Tempo pieno")
    assert first.url == "https://acmefinta.bamboohr.com/careers/42" and first.external_id == "bamboohr:acmefinta:42"
    assert second.location == "Da remoto" and second.description is None


def test_pinpoint_salary_and_deadline() -> None:
    first, second = _ats("https://acmefinta.pinpointhq.com/",
                         {"https://acmefinta.pinpointhq.com/postings.json": "ats/pinpoint.json"})
    assert (first.salary_min, first.salary_max, first.salary_unit) == (28000, 32000, "ral")
    assert first.expires_at == "2026-12-31T23:59:00.000Z" and first.contract == "Full Time"
    assert first.description == "Gestione del magazzino. Carico e scarico." and first.location == "Bergamo"
    assert second.salary_min is None and second.location == "Da remoto"


def test_manatal_maps_results() -> None:
    first, second = _ats("https://www.careers-page.com/acmefinta",
                         {"https://api.manatal.com/open/v3/career-page/acmefinta/jobs/": "ats/manatal.json"})
    assert (first.title, first.location, first.company) == ("Magazziniere", "Bergamo, Lombardia, Italy", "Acme Finta")
    assert first.url == "https://www.careers-page.com/acmefinta/job/abcd1234"
    assert second.location == "Da remoto" and second.company == "acmefinta"


def test_new_vendors_filter_by_roles() -> None:
    jobs = _ats("https://acmefinta.bamboohr.com/careers",
                {"https://acmefinta.bamboohr.com/careers/list": "ats/bamboohr.json"}, SearchQuery(roles=["contabile"]))
    assert [j.title for j in jobs] == ["Contabile"]


def test_bamboohr_unknown_company_is_an_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://www.bamboohr.com/"})
    source = Source(profile_id=uuid.uuid4(), kind="ats", config={"url": "https://nessuna.bamboohr.com/careers"})
    with pytest.raises(RuntimeError, match="bamboohr"):
        get_adapter("ats").fetch(source, SearchQuery(), client=httpx.Client(transport=httpx.MockTransport(handler)))


def _ats_with(url: str, handler: object) -> list:  # type: ignore[type-arg]
    source = Source(profile_id=uuid.uuid4(), kind="ats", config={"url": url})
    return get_adapter("ats").fetch(source, SearchQuery(),
                                    client=httpx.Client(transport=httpx.MockTransport(handler)))  # type: ignore[arg-type]


@pytest.mark.parametrize("nxt", ["https://evil.tld/.manatal.com/", "https://localhost/x?.manatal.com/",
                                 "http://api.manatal.com/open/v3/career-page/acmefinta/jobs/?page=2"])
def test_manatal_next_page_only_on_the_api_host(nxt: str) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, json={"next": nxt, "results": [{"id": 1, "hash": "h1", "position_name": "Cuoco"}]})
    jobs = _ats_with("https://www.careers-page.com/acmefinta", handler)
    assert [j.title for j in jobs] == ["Cuoco"]
    assert seen == ["https://api.manatal.com/open/v3/career-page/acmefinta/jobs/"]


def test_manatal_follows_next_page_on_the_api_host() -> None:
    page2 = "https://api.manatal.com/open/v3/career-page/acmefinta/jobs/?page=2"

    def handler(request: httpx.Request) -> httpx.Response:
        first = str(request.url) != page2
        return httpx.Response(200, json={"next": page2 if first else None,
                                         "results": [{"id": 1 if first else 2, "position_name": "Cuoco" if first else "Barista"}]})
    assert [j.title for j in _ats_with("https://www.careers-page.com/acmefinta", handler)] == ["Cuoco", "Barista"]


@pytest.mark.parametrize(("url", "body", "vendor"), [
    ("https://acmefinta.teamtailor.com/jobs", "<rss><channel><item><title>Rotto", "teamtailor"),
    ("https://acmefinta.breezy.hr/", '{"errore": "non è una lista"}', "breezy"),
    ("https://acmefinta.breezy.hr/", '[1, 2]', "breezy"),
])
def test_unexpected_feed_or_json_is_a_readable_error(url: str, body: str, vendor: str) -> None:
    with pytest.raises(RuntimeError, match=f"{vendor}: lettura non riuscita"):
        _ats_with(url, lambda request: httpx.Response(200, text=body))


def test_new_remote_sources_are_on_by_default() -> None:
    status = {kind: st for kind, _name, st in DEFAULT_SOURCES}  # accese su richiesta dell'utente (03/12/2026)
    assert all(status[k] == "attiva" for k in NEW_REMOTE)


def test_jobicy_italy_filter_salary_and_hourly_limit() -> None:
    seen: list[str] = []
    source, jobs = _remote("jobicy", {"https://jobicy.com/api/jobs": "sources/jobicy.json"}, seen=seen)
    assert [j.title for j in jobs] == ["Data analyst"]  # USA fuori, tedesco fuori
    job = jobs[0]
    assert "geo=italy" in seen[0] and job.raw["attribution"] == "via Jobicy"
    assert job.url == job.apply_url == "https://jobicy.com/jobs/1001-data-analyst"
    assert (job.salary_min, job.salary_max, job.salary_unit) == (40000, 50000, "ral")
    assert job.expires_at == "2026-12-20T23:59:59+00:00" and job.company == "Acme Finta"
    # termini di Jobicy: al più una lettura l'ora
    assert source.config.get("ultima_lettura")
    seen.clear()
    _again, more = _remote("jobicy", {"https://jobicy.com/api/jobs": "sources/jobicy.json"}, config=source.config,
                           seen=seen)
    assert more == [] and seen == []
    old = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    _late, jobs = _remote("jobicy", {"https://jobicy.com/api/jobs": "sources/jobicy.json"},
                          config={"ultima_lettura": old})
    assert len(jobs) == 1


def test_himalayas_first_page_only_and_no_expired() -> None:
    seen: list[str] = []
    _source, jobs = _remote("himalayas", {"https://himalayas.app/jobs/api/search": "sources/himalayas.json"},
                            query=SearchQuery(roles=["data analyst", "support"]), seen=seen)
    assert [j.title for j in jobs] == ["Data analyst", "Support agent"]
    assert all("country=IT" in u and "page=" not in u for u in seen) and len(seen) == 2
    first, second = jobs
    assert first.apply_url == "https://himalayas.app/companies/acme-finta/jobs/data-analyst"
    assert first.raw["attribution"] == "via Himalayas" and first.salary_unit == "ral" and first.salary_min == 40000
    assert first.expires_at and first.posted_at
    assert second.salary_min is None and second.location == "Da remoto"


def test_weworkremotely_keeps_world_and_europe() -> None:
    _source, jobs = _remote("weworkremotely", {"https://weworkremotely.com/remote-jobs.rss": "sources/weworkremotely.rss"})
    assert [(j.company, j.title) for j in jobs] == [("Acme Finta", "Data Analyst"), ("Beta Finta", "Customer Support")]
    first = jobs[0]
    assert first.location == "Anywhere in the World" and first.contract == "Full-Time"
    assert first.url == "https://weworkremotely.com/remote-jobs/acme-finta-data-analyst"
    assert first.raw["attribution"] == "via We Work Remotely" and first.posted_at


def test_hn_reads_latest_thread_and_keeps_open_to_italy() -> None:
    seen: list[str] = []
    _source, jobs = _remote("hn_hiring", {"https://hn.algolia.com/api/v1/search_by_date": "sources/hn_search.json",
                                          "https://hn.algolia.com/api/v1/items/": "sources/hn_item.json"}, seen=seen)
    assert seen[1] == "https://hn.algolia.com/api/v1/items/50000001"
    assert [(j.company, j.title, j.location) for j in jobs] == [("Acme Finta", "Data Engineer", "REMOTE (EU)"),
                                                                 ("Gamma Finta", "Sviluppatore web", "Milano")]
    first = jobs[0]
    assert first.url == "https://news.ycombinator.com/item?id=50000011" and first.external_id == "hn:50000011"
    assert first.description and "https://esempio.it/jobs" in first.description
    assert first.raw["attribution"] == "via Hacker News" and first.posted_at == "2026-12-01T16:05:00.000Z"


def test_hn_without_thread_returns_nothing() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"hits": [{"objectID": "1", "title": "Ask HN: Who wants to be hired?"}]})
    source = Source(profile_id=uuid.uuid4(), kind="hn_hiring", config={})
    assert get_adapter("hn_hiring").fetch(source, SearchQuery(),
                                          client=httpx.Client(transport=httpx.MockTransport(handler))) == []
