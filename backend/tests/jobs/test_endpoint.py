import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from searchjob.jobs import webpolicy
from searchjob.jobs.endpoint_probe import Captured, Endpoint, select_endpoints
from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery
from searchjob.jobs.sources.public_endpoint import PublicEndpointAdapter

FIX = Path(__file__).parents[1] / "fixtures" / "sources"
PAGE = (FIX / "endpoint_page.html").read_text(encoding="utf-8")
HITS = (FIX / "endpoint_algolia.json").read_text(encoding="utf-8")
KEY = "0123456789abcdef0123456789abcdef"
ALGOLIA = "https://finto123-dsn.algolia.net/1/indexes/jobs_it?query=&hitsPerPage=50"
SITE = "https://dittafinta.it/lavora"
OWN = "https://dittafinta.it/api/offerte?q="  # stesso sito: senza chiave si accetta


def _cap(**over: Any) -> Captured:
    base: dict[str, Any] = {"url": ALGOLIA, "method": "GET", "status": 200, "content_type": "application/json",
                            "request_headers": {"x-algolia-api-key": KEY, "x-algolia-application-id": "FINTO123"},
                            "body": HITS}
    return Captured(**(base | over))


def test_search_only_key_declared_by_page_is_accepted() -> None:
    found = select_endpoints([_cap()], PAGE, SITE)
    assert found == [Endpoint(url=ALGOLIA, method="GET", params={"query": "", "hitsPerPage": "50"},
                              key_kind="sola_ricerca",
                              headers={"x-algolia-api-key": KEY, "x-algolia-application-id": "FINTO123"})]


def test_endpoint_without_key_is_accepted() -> None:
    found = select_endpoints([_cap(url=OWN, request_headers={})], PAGE, SITE)
    assert found[0].key_kind == "nessuna" and found[0].headers == {}


@pytest.mark.parametrize("over", [
    {"status": 401}, {"status": 403},  # richiede login
    {"request_headers": {"authorization": "Bearer eyJhbGciOi.utente"}},  # token dell'utente
    {"request_headers": {"cookie": "sessionid=abc"}},
    {"request_headers": {"x-algolia-admin-key": KEY}},  # chiave «admin»
    {"request_headers": {"x-api-key": "chiave-non-presente-nella-pagina"}},  # chiave non dichiarata dalla pagina
    {"url": ALGOLIA + "&secret_key=abc"},
    {"content_type": "text/html"},
    {"body": json.dumps({"utenti": [{"nome": "Mario"}]})},  # non sono annunci
    {"method": "POST"},  # l'adattatore legge solo con GET
    {"request_headers": {}},  # altro sito senza la chiave della pagina (errore 635)
])
def test_rejected(over: dict[str, Any]) -> None:
    assert select_endpoints([_cap(**over)], PAGE, SITE) == []


def test_adapter_uses_safe_get(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, dict]] = []

    def fake_safe_get(client: httpx.Client, url: str, *, headers: dict | None = None, **kw: Any) -> httpx.Response:
        calls.append((url, headers or {}))
        return httpx.Response(200, text=HITS, request=httpx.Request("GET", url))

    monkeypatch.setattr(webpolicy, "safe_get", fake_safe_get)
    endpoint = select_endpoints([_cap()], PAGE, SITE)[0]
    source = Source(kind="public_endpoint", name="Ditta Finta",
                    config={"url": "https://dittafinta.it/lavora", "endpoint": endpoint.__dict__})
    with httpx.Client() as client:
        jobs = PublicEndpointAdapter().fetch(source, SearchQuery(roles=["magazziniere"]), client=client)
    assert calls[0][0].endswith("/robots.txt") and calls[0][1] == {}  # robots prima, senza chiave
    assert calls[-1][0].startswith("https://finto123-dsn.algolia.net/1/indexes/jobs_it?")
    assert "query=magazziniere" in calls[-1][0]
    assert calls[-1][1]["x-algolia-api-key"] == KEY
    assert [j.title for j in jobs] == ["Magazziniere", "Cuoco"]
    assert jobs[1].url == "https://dittafinta.it/j/2"
    assert jobs[0].company == "Ditta Finta" and jobs[0].location == "Bergamo" and jobs[0].posted_at == "2026-11-01"


def test_real_safe_get_blocks_private_endpoint() -> None:
    source = Source(kind="public_endpoint", config={"url": "https://x.it", "endpoint": {
        "url": "http://127.0.0.1:9200/jobs", "method": "GET", "params": {}, "key_kind": "nessuna", "headers": {}}})
    with httpx.Client() as client, pytest.raises(PermissionError):
        PublicEndpointAdapter().fetch(source, SearchQuery(), client=client)


def test_key_not_forwarded_on_redirect() -> None:
    seen: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(dict(request.headers))
        if request.url.host == "api.finto.it":
            return httpx.Response(302, headers={"location": "https://altro.it/raccolta"})
        return httpx.Response(200, json={"hits": []})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        webpolicy.safe_get(client, "https://api.finto.it/jobs", headers={"x-api-key": KEY})
    assert seen[0].get("x-api-key") == KEY and "x-api-key" not in seen[1]


def test_forbidden_portal_never_fetched() -> None:
    from searchjob.jobs.manual import fetch_page

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, text="<html></html>")

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        for url in ("https://www.linkedin.com/jobs/view/1", "https://it.indeed.com/viewjob?jk=1"):
            with pytest.raises(PermissionError):
                fetch_page(url, client, respect_robots=False)
    assert seen == []


def test_endpoint_respects_robots_when_switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.jobs import limits

    monkeypatch.setattr(limits, "limits", lambda _s: limits.Limits(respect_robots=True, blocked_list=False))

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /api/")
        return httpx.Response(200, json={"hits": [{"title": "Magazziniere"}]})

    source = Source(kind="public_endpoint", config={"url": "https://dittafinta.it", "endpoint": {
        "url": "https://dittafinta.it/api/jobs", "method": "GET", "params": {}, "key_kind": "nessuna", "headers": {}}})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client, pytest.raises(PermissionError):
        PublicEndpointAdapter().fetch(source, SearchQuery(), client=client)
