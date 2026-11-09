"""Debito rinviato dalla Fase 2 (Fase 3, Task 1–2)."""

import uuid
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.jobs import webpolicy
from searchjob.jobs.manual import fetch_page
from searchjob.jobs.sources import jsonld

API = settings.API_V1_STR


def _client(routes: dict[str, httpx.Response]) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(
        lambda r: routes.get(str(r.url), httpx.Response(404))))


@pytest.fixture(autouse=True)
def _fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))


def test_redirect_to_private_blocked() -> None:
    client = _client({"https://esempio.it/lavora": httpx.Response(302, headers={"location": "http://127.0.0.1/admin"}),
                      "http://127.0.0.1/admin": httpx.Response(200, text="segreto")})
    with pytest.raises(PermissionError):
        webpolicy.safe_get(client, "https://esempio.it/lavora")
    ok = _client({"https://a.it/x": httpx.Response(301, headers={"location": "/y"}),
                  "https://a.it/y": httpx.Response(200, text="ok")})
    assert webpolicy.safe_get(ok, "https://a.it/x").text == "ok"


def test_dns_private_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(webpolicy, "resolve", lambda host: ["10.0.0.5"] if host == "interno.esempio.it" else [])
    client = _client({"https://interno.esempio.it/": httpx.Response(200, text="x")})
    with pytest.raises(PermissionError):
        webpolicy.safe_get(client, "https://interno.esempio.it/")
    with pytest.raises(PermissionError):
        fetch_page("https://interno.esempio.it/", client)


def test_robots_401_disallows() -> None:
    client = _client({"https://chiuso.it/robots.txt": httpx.Response(401),
                      "https://chiuso.it/lavora": httpx.Response(200, text="pagina")})
    with pytest.raises(PermissionError):
        fetch_page("https://chiuso.it/lavora", client)
    open_site = _client({"https://aperto.it/lavora": httpx.Response(200, text="pagina")})
    assert fetch_page("https://aperto.it/lavora", open_site) == "pagina"  # robots 404 = consentito


def test_robots_and_page_use_limiter(monkeypatch: pytest.MonkeyPatch) -> None:
    waited: list[str] = []

    class Spy(jsonld.DomainRateLimiter):
        def wait(self, url: str) -> None:
            waited.append(url)

    monkeypatch.setattr(jsonld, "limiter", Spy(0))
    fetch_page("https://aperto.it/lavora", _client({"https://aperto.it/lavora": httpx.Response(200, text="p")}))
    assert waited == ["https://aperto.it/robots.txt", "https://aperto.it/lavora"]


def _profile(client: TestClient, h: dict[str, str]) -> str:
    return client.post(f"{API}/profiles/", json={"name": f"Cfg {uuid.uuid4().hex[:4]}"}, headers=h).json()["id"]


@pytest.mark.parametrize("body", [
    {"kind": "jsonld", "config": {"url": "http://192.168.1.2/lavora"}},
    {"kind": "jsonld", "config": {"url": "ftp://esempio.it/x"}},
    {"kind": "jsonld", "config": {}},
    {"kind": "ats", "config": {"url": "https://www.esempio.it/carriere"}},
    {"kind": "ats", "config": {"vendor": "personio", "tenant": "127.0.0.1:8000"}},
])
def test_source_config_validated_422(client: TestClient, superuser_token_headers: dict[str, str],
                                     body: dict[str, Any]) -> None:
    pid = _profile(client, superuser_token_headers)
    r = client.post(f"{API}/profiles/{pid}/sources", json=body, headers=superuser_token_headers)
    assert r.status_code == 422, r.text


def test_valid_source_config_normalized(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    pid = _profile(client, superuser_token_headers)
    r = client.post(f"{API}/profiles/{pid}/sources", headers=superuser_token_headers,
                    json={"kind": "ats", "config": {"url": "https://jobs.lever.co/acme"}}).json()
    assert r["config"] == {"url": "https://jobs.lever.co/acme", "vendor": "lever", "tenant": "acme"}


def test_adzuna_partial_save_keeps_other_part(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    from searchjob.jobs.sources.adzuna import adzuna_keys

    vault.reset()
    vault.setup("password-test")
    url, h = f"{API}/settings/sources/keys", superuser_token_headers
    client.put(url, json={"adzuna_app_id": "id1", "adzuna_app_key": "k1"}, headers=h)
    client.put(url, json={"adzuna_app_key": "k2"}, headers=h)
    assert adzuna_keys() == ("id1", "k2")
    assert client.get(url, headers=h).json()["adzuna"] is True
    client.put(url, json={"adzuna_app_id": ""}, headers=h)
    assert adzuna_keys() == ("", "k2") and client.get(url, headers=h).json()["adzuna"] is False
    vault.delete_secret("api:adzuna_key")
    vault.put_secret("api:adzuna", "vecchio:formato")  # chiave salvata con la versione precedente
    assert adzuna_keys() == ("vecchio", "formato")


def test_private_urls_allowed_only_with_dev_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    assert webpolicy.private("http://localhost:8765/x")
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", True)
    assert not webpolicy.private("http://localhost:8765/x")
    assert webpolicy.private("file:///etc/passwd")  # lo schema resta sempre controllato
