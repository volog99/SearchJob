"""Oggetti JSON che diventano annunci (errore 635): titolo plausibile, link o id e un indizio d'annuncio."""

import json
from typing import Any

import pytest

from searchjob.jobs import embedded_json, json_jobs, render
from searchjob.jobs.endpoint_probe import Captured, public_data, select_endpoints
from searchjob.jobs.json_jobs import job_list, looks_like_job

PAGE_URL = "https://ditta-finta.it/lavora-con-noi"
KEY = "0123456789abcdef0123456789abcdef"
# lista dei fornitori di un banner dei cookie finto (forma dei CMP: id, nome, informativa, finalità)
VENDORS = {"vendorListVersion": 9, "vendors": [
    {"id": i, "name": f"Pubblicità Finta {i} Srl", "policyUrl": f"https://cmp-finto.example/privacy/{i}",
     "purposes": [1, 2, 7], "legIntPurposes": [], "cookieMaxAgeSeconds": 31536000} for i in range(1, 40)]}
# un CMP che dà anche l'indirizzo del fornitore: resta una lista di nomi, non di annunci
VENDORS_URL = {"vendors": [{"id": f"v{i}", "name": f"Fornitore {i}", "url": f"https://fornitore{i}.example"}
                           for i in range(1, 10)]}
JOBS = [{"id": 11, "title": "Magazziniere", "url": "/lavoro/11"}, {"id": 12, "title": "Cuoco", "url": "/lavoro/12"}]
ARTICLES = [{"id": i, "title": f"Novità numero {i}", "url": f"/blog/novita-{i}"} for i in range(5)]
COOKIE_CATEGORIES = [{"id": "c1", "title": "Cookie tecnici", "url": "/privacy#tecnici"},
                     {"id": "c2", "title": "Cookie di statistica", "url": "/privacy#statistica"}]
SLIDES = [{"id": 1, "title": "Benvenuti", "url": "/"}, {"id": 2, "title": "Chi siamo", "url": "/chi-siamo"}]


def _cap(url: str, body: Any, **over: Any) -> Captured:
    base: dict[str, Any] = {"url": url, "method": "GET", "status": 200, "content_type": "application/json",
                            "request_headers": {}, "body": json.dumps(body)}
    return Captured(**(base | over))


@pytest.mark.parametrize("data", [VENDORS, VENDORS_URL, [{"id": 1, "name": "Marketing", "url": "/categoria/1"}],
                                  ARTICLES, COOKIE_CATEGORIES, SLIDES,
                                  [{"title": "Magazziniere"}, {"title": "Cuoco"}],  # né link né id
                                  [{"title": "Cuoco", "location": "Bergamo"}],  # campo da annuncio, ma né link né id
                                  [{"title": "Cuoco", "id": True, "location": "Bergamo"}],  # `True` non è un id
                                  [{"title": "https://ditta-finta.it/x", "url": "/lavoro/x"}],  # titolo = indirizzo
                                  [{"title": "12345", "url": "/lavoro/3"}], [{"title": "  ", "url": "/lavoro/3"}],
                                  [{"title": "x" * 400, "url": "/lavoro/3"}], [], {}, None, "Magazziniere", 5])
def test_not_jobs(data: Any) -> None:
    assert job_list(data) == []


@pytest.mark.parametrize("item", [
    {"title": "Magazziniere", "url": "/lavoro/1"}, {"id": 3, "title": "Cuoco", "url": "/jobs/3"},
    {"jobTitle": "Cuoco", "jobId": "A-7"},  # l'id stesso dice «annuncio»
    {"titolo": "Autista", "slug": "autista-patente-c", "sede": "Bergamo"},
    {"position": "Elettricista", "absolute_url": "https://x.it/carriere/1"},
    {"title": "Grafico", "url": "https://jobs.lever.co/finta/0a1b"},  # bacheca di un ATS
    {"title": "Grafico", "url": "/j/10"},
    {"name": "Saldatore", "id": 4, "location": "Bergamo"},  # `name` con un campo da annuncio
    {"name": "Barista", "url": "/b", "company": {"name": "Bar Finto"}},
    {"@type": "JobPosting", "title": "Infermiere"},  # schema.org: il tipo basta come riferimento
    {"@type": ["JobPosting", "Thing"], "title": "Infermiere"},
])
def test_jobs(item: dict[str, Any]) -> None:
    assert looks_like_job(item) and job_list({"dati": {"offerte": [item, item]}}) == [item, item]


def test_name_or_title_alone_is_not_enough() -> None:
    assert not looks_like_job({"name": "Saldatore", "id": 4})
    assert not looks_like_job({"name": "Saldatore", "url": "/s"})
    assert not looks_like_job({"title": "Saldatore", "id": 4})  # nessun indizio d'annuncio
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
    ats = _cap("https://boards-api.greenhouse.io/v1/boards/dittafinta/jobs", {"jobs": JOBS})
    search = _cap("https://finto-dsn.algolia.net/1/indexes/jobs", {"hits": JOBS},
                  request_headers={"x-algolia-api-key": KEY})
    undeclared = _cap("https://finto-dsn.algolia.net/1/indexes/jobs", {"hits": JOBS},
                      request_headers={"x-algolia-api-key": "chiave-non-nella-pagina"})
    page_html = f"<script>algolia('{KEY}')</script>"
    assert len(public_data([ats, search], page_html, PAGE_URL)) == 2
    assert public_data([undeclared], page_html, PAGE_URL) == []


@pytest.mark.parametrize(("query", "page_html", "read"), [
    (f"apiKey={KEY}", f"<script>cerca('{KEY}')</script>", True),  # chiave lunga, scritta intera nella pagina
    ("key=en", '<html lang="en"><p>en</p></html>', False),  # due lettere scritte nella pagina: non è una chiave
    (f"apiKey={KEY}", f"<script>cerca('{KEY}xyz')</script>", False),  # solo dentro un'altra parola
    (f"apiKey={KEY}", "<p>niente</p>", False),
])
def test_search_key_in_query(query: str, page_html: str, read: bool) -> None:
    cap = _cap(f"https://finto-dsn.algolia.net/1/indexes/jobs?{query}", {"hits": JOBS})
    assert bool(public_data([cap], page_html, PAGE_URL)) is read


def test_cmp_with_its_id_in_the_page_is_not_a_search_service() -> None:
    """Un CMP mette il suo id nella pagina e lo manda nella richiesta: non è un servizio di ricerca."""
    page_html = f"<script>window.cmpConfig = {{apiKey: '{KEY}'}}</script>"
    cmp = _cap(f"https://cmp-finto.example/vendors.json?apiKey={KEY}", {"jobs": JOBS},
               request_headers={"x-api-key": KEY})
    assert public_data([cmp], page_html, PAGE_URL) == []
    assert select_endpoints([cmp], page_html, PAGE_URL) == []


def test_title_keys_are_the_fields_title_keys() -> None:
    assert json_jobs.FIELDS["title"] == json_jobs.TITLE_KEYS and "name" in json_jobs.TITLE_KEYS
