"""Oggetti JSON che diventano annunci (errore 635): titolo plausibile e link o id, `name` da solo non basta."""

import json
from typing import Any

import pytest

from searchjob.jobs import embedded_json, json_jobs, render
from searchjob.jobs.endpoint_probe import (
    Captured,
    public_data,
    same_site,
    select_endpoints,
)
from searchjob.jobs.json_jobs import job_list, looks_like_job

PAGE_URL = "https://ditta-finta.it/lavora-con-noi"
# lista dei fornitori di un banner dei cookie finto (forma dei CMP: id, nome, informativa, finalità)
VENDORS = {"vendorListVersion": 9, "vendors": [
    {"id": i, "name": f"Pubblicità Finta {i} Srl", "policyUrl": f"https://cmp-finto.example/privacy/{i}",
     "purposes": [1, 2, 7], "legIntPurposes": [], "cookieMaxAgeSeconds": 31536000} for i in range(1, 40)]}
# un CMP che dà anche l'indirizzo del fornitore: resta una lista di nomi, non di annunci
VENDORS_URL = {"vendors": [{"id": f"v{i}", "name": f"Fornitore {i}", "url": f"https://fornitore{i}.example"}
                           for i in range(1, 10)]}
JOBS = [{"id": 11, "title": "Magazziniere", "url": "/lavoro/11"}, {"id": 12, "title": "Cuoco", "url": "/lavoro/12"}]


def _cap(url: str, body: Any, **over: Any) -> Captured:
    base: dict[str, Any] = {"url": url, "method": "GET", "status": 200, "content_type": "application/json",
                            "request_headers": {}, "body": json.dumps(body)}
    return Captured(**(base | over))


@pytest.mark.parametrize("data", [VENDORS, VENDORS_URL, [{"id": 1, "name": "Marketing", "url": "/categoria/1"}],
                                  [{"title": "Magazziniere"}, {"title": "Cuoco"}],  # né link né id
                                  [{"title": "https://ditta-finta.it/x", "url": "/x"}],  # il titolo è un indirizzo
                                  [{"title": "12345", "id": 3}], [{"title": "  ", "id": 3}],
                                  [{"title": "x" * 400, "id": 3}], [], {}, None, "Magazziniere", 5])
def test_not_jobs(data: Any) -> None:
    assert job_list(data) == []


@pytest.mark.parametrize("item", [
    {"title": "Magazziniere", "url": "/lavoro/1"}, {"jobTitle": "Cuoco", "jobId": "A-7"},
    {"titolo": "Autista", "slug": "autista-patente-c"}, {"position": "Elettricista", "absolute_url": "https://x.it/1"},
    {"name": "Saldatore", "id": 4, "location": "Bergamo"},  # `name` con un campo da annuncio
    {"name": "Barista", "url": "/b", "company": {"name": "Bar Finto"}},
    {"@type": "JobPosting", "title": "Infermiere"},  # schema.org: il tipo basta come riferimento
])
def test_jobs(item: dict[str, Any]) -> None:
    assert looks_like_job(item) and job_list({"dati": {"offerte": [item, item]}}) == [item, item]


def test_name_alone_is_not_a_title() -> None:
    assert not looks_like_job({"name": "Saldatore", "id": 4})
    assert not looks_like_job({"name": "Saldatore", "url": "/s"})
    # servizio di un banner dei cookie con descrizione e data: non è un annuncio
    assert not looks_like_job({"id": "s1", "name": "Statistiche Finte", "description": "Misura le visite",
                               "createdAt": "2026-01-01"})


def test_only_the_job_like_items_of_a_mostly_job_list() -> None:
    noise = {"id": 99, "name": "Banner"}
    assert job_list([*JOBS, JOBS[0], noise]) == [*JOBS, JOBS[0]]
    assert job_list([noise, noise, noise, JOBS[0]]) == []  # la maggioranza del campione non è di annunci


def test_vendor_list_in_page_data_gives_no_jobs() -> None:
    html = f'<script id="__NEXT_DATA__" type="application/json">{json.dumps({"cmp": VENDORS})}</script>'
    assert embedded_json.postings(html) == []


@pytest.mark.parametrize(("url", "page", "same"), [
    ("https://api.ditta-finta.it/offerte", PAGE_URL, True), ("https://ditta-finta.it/x", "https://www.ditta-finta.it/", True),
    ("https://cmp-finto.example/vendors.json", PAGE_URL, False), ("https://ditta-finta.it.evil.example/x", PAGE_URL, False),
    ("https://lavoro.ditta.co.uk/a", "https://www.ditta.co.uk/", True), ("https://altra.co.uk/a", "https://ditta.co.uk/", False),
    ("https://x.it/", "", False),
])
def test_same_site(url: str, page: str, same: bool) -> None:
    assert same_site(url, page) is same


def test_third_party_responses_are_not_jobs() -> None:
    """Il caso reale dell'errore 635: il banner dei cookie carica da un dominio di terzi una lista di nomi."""
    caps = [_cap("https://cmp-finto.example/vendor-list.json", VENDORS),
            _cap("https://cdn-terzi.example/feed.json", {"jobs": JOBS})]  # annunci, ma non di questo sito
    rendered = render.Rendered(html="<html></html>", json_responses=caps)
    assert public_data(caps, "", PAGE_URL) == []
    assert select_endpoints(caps, "", PAGE_URL) == []
    assert render.jobs(rendered, PAGE_URL, "recipe_page") == []


def test_same_site_vendor_list_still_gives_no_jobs() -> None:
    caps = [_cap("https://ditta-finta.it/cmp/vendor-list.json", VENDORS)]  # CMP servito dal sito stesso
    assert render.jobs(render.Rendered(html="", json_responses=caps), PAGE_URL, "recipe_page") == []


def test_same_site_jobs_are_read() -> None:
    caps = [_cap("https://api.ditta-finta.it/offerte", {"jobs": JOBS})]
    jobs = render.jobs(render.Rendered(html="", json_responses=caps), PAGE_URL, "recipe_page")
    assert [(j.title, j.url) for j in jobs] == [("Magazziniere", "https://ditta-finta.it/lavoro/11"),
                                                ("Cuoco", "https://ditta-finta.it/lavoro/12")]
    assert [e.url for e in select_endpoints(caps, "", PAGE_URL)] == ["https://api.ditta-finta.it/offerte"]


def test_known_ats_and_declared_search_key_are_read() -> None:
    key = "0123456789abcdef0123456789abcdef"
    ats = _cap("https://boards-api.greenhouse.io/v1/boards/dittafinta/jobs", {"jobs": JOBS})
    search = _cap("https://finto-dsn.algolia.net/1/indexes/jobs", {"hits": JOBS},
                  request_headers={"x-algolia-api-key": key})
    undeclared = _cap("https://finto-dsn.algolia.net/1/indexes/jobs", {"hits": JOBS},
                      request_headers={"x-algolia-api-key": "chiave-non-nella-pagina"})
    page_html = f"<script>algolia('{key}')</script>"
    assert len(public_data([ats, search], page_html, PAGE_URL)) == 2
    assert public_data([undeclared], page_html, PAGE_URL) == []


def test_title_keys_are_the_fields_title_keys() -> None:
    assert json_jobs.FIELDS["title"] == json_jobs.TITLE_KEYS and "name" in json_jobs.TITLE_KEYS
