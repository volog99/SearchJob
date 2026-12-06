from typing import Any

import httpx
import pytest
import respx

from searchjob.core.vault import vault
from searchjob.jobs import websearch
from searchjob.jobs.websearch import DdgsBackend, TavilyBackend, WebResult, get_backend
from tests.utils.keys import set_test_key


@respx.mock
def test_tavily_maps_results() -> None:
    route = respx.post("https://api.tavily.com/search").mock(return_value=httpx.Response(200, json={
        "results": [{"url": "https://acme.it/lavora-con-noi", "title": "Lavora con noi", "content": "Posizioni aperte"},
                    {"url": "", "title": "vuoto"}]}))
    results = TavilyBackend("chiave-finta").search("lavora con noi Bergamo", max_results=5)
    assert results == [WebResult(url="https://acme.it/lavora-con-noi", title="Lavora con noi",
                                 snippet="Posizioni aperte")]
    sent = route.calls[0].request
    assert sent.headers["Authorization"] == "Bearer chiave-finta"
    assert b'"max_results":5' in sent.content.replace(b" ", b"")


def test_ddgs_backend_wraps_library(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    class FakeDDGS:
        def text(self, query: str, **kw: Any) -> list[dict[str, Any]]:
            seen.update(query=query, **kw)
            return [{"title": "Carriere Acme", "href": "https://acme.it/carriere", "body": "Unisciti a noi"},
                    {"title": "senza link"}]

    monkeypatch.setattr(websearch, "DDGS", FakeDDGS)
    assert DdgsBackend().search("carriere Bergamo", max_results=3) == [
        WebResult(url="https://acme.it/carriere", title="Carriere Acme", snippet="Unisciti a noi")]
    assert seen["query"] == "carriere Bergamo" and seen["max_results"] == 3 and seen["region"] == "it-it"


@respx.mock
def test_backend_error_returns_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    respx.post("https://api.tavily.com/search").mock(return_value=httpx.Response(401))
    backend = TavilyBackend("chiave-errata")
    assert backend.search("x") == [] and backend.last_error and "Tavily" in backend.last_error

    class Broken:
        def text(self, query: str, **kw: Any) -> list[dict[str, Any]]:
            raise RuntimeError("ratelimit")

    monkeypatch.setattr(websearch, "DDGS", Broken)
    ddgs = DdgsBackend()
    assert ddgs.search("x") == [] and ddgs.last_error and "ratelimit" not in ddgs.last_error


def test_get_backend_prefers_tavily_key() -> None:
    vault.reset()
    vault.setup("password-test")
    assert isinstance(get_backend(), DdgsBackend)
    set_test_key("tavily", {"api_key": "chiave"})
    assert isinstance(get_backend(), TavilyBackend)
    vault.lock()
    assert isinstance(get_backend(), TavilyBackend)  # R9: il blocco non chiude le chiavi delle fonti


def test_get_backend_reads_brave_key_saved_by_the_connector_library() -> None:
    """La libreria dei connettori salva il segreto comune `api:brave`: va letto anche senza le Chiavi API."""
    vault.reset()
    vault.setup("password-test")
    vault.put_secret("api:brave", "chiave-brave-finta")
    backend = get_backend()
    assert isinstance(backend, websearch.BraveBackend) and backend.key == "chiave-brave-finta"
    assert backend.key_id is None
    set_test_key("brave", {"api_key": "chiave-registro"})
    backend = get_backend()
    assert isinstance(backend, websearch.BraveBackend) and backend.key == "chiave-registro" and backend.key_id
