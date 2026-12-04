"""Libreria dei plugin (spec Selezione rapida §5.4): scarica, controlla l'hash, stessa validazione del .zip."""

import hashlib
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml
from sqlmodel import Session, delete, select

from searchjob.catalog import files
from searchjob.core.config import settings
from searchjob.jobs import webpolicy
from searchjob.plugins import install as plugin_install
from searchjob.plugins import library
from searchjob.plugins.models import Plugin
from tests.plugins.test_plugins import _valid, _zip

API = f"{settings.API_V1_STR}/plugins/library"
PACKAGE = _zip(_valid())
URL = "https://example.com/plugin-testi.zip"


@pytest.fixture()
def env(client: Any, db: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    monkeypatch.setattr(plugin_install, "PLUGINS_DIR", tmp_path / "plugins")
    monkeypatch.setattr(files, "CATALOG_DIR", tmp_path)
    entries = {"testi": {"nome": "Testi", "descrizione": "Comandi di testo", "autore": "Prova", "fonte": URL,
                         "url": URL, "sha256": hashlib.sha256(PACKAGE).hexdigest()},
               "manomesso": {"nome": "Manomesso", "url": URL, "sha256": "0" * 64},
               "senza_hash": {"nome": "Senza hash", "url": URL}}
    (tmp_path / "plugins.yaml").write_text(yaml.safe_dump(entries), encoding="utf-8")
    downloads: list[str] = []
    monkeypatch.setattr(library, "download", lambda url, **kw: downloads.append(url) or PACKAGE)
    db.exec(delete(Plugin))  # type: ignore[call-overload]
    db.commit()
    return {"client": client, "db": db, "downloads": downloads}


def test_install_from_library_checks_hash(env: dict[str, Any], superuser_token_headers: dict[str, str]) -> None:
    client, db = env["client"], env["db"]
    r = client.post(f"{API}/testi", headers=superuser_token_headers)
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "testi" and env["downloads"] == [URL]
    again = client.post(f"{API}/testi", headers=superuser_token_headers)
    assert again.status_code == 409 and "Aggiorna" in again.json()["detail"]
    assert client.post(f"{API}/testi?replace=true", headers=superuser_token_headers).status_code == 200
    for bad in ("manomesso", "senza_hash"):
        r = client.post(f"{API}/{bad}", headers=superuser_token_headers)
        assert r.status_code == 422 and "SHA-256" in r.json()["detail"], r.text
    assert [p.name for p in db.exec(select(Plugin)).all()] == ["testi"]


def test_library_only_for_admin_and_unknown(env: dict[str, Any], normal_user_token_headers: dict[str, str],
                                           superuser_token_headers: dict[str, str]) -> None:
    client = env["client"]
    assert client.post(f"{API}/testi", headers=normal_user_token_headers).status_code == 403
    assert client.post(f"{API}/inesistente", headers=superuser_token_headers).status_code == 404
    assert env["downloads"] == []


def test_download_refuses_plain_http() -> None:
    with pytest.raises(plugin_install.PluginError):
        library.download("http://example.com/plugin.zip", private=webpolicy.private)


def _hops(routes: dict[str, httpx.Response]) -> tuple[httpx.Client, list[str]]:
    asked: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        return routes.get(str(request.url), httpx.Response(404))

    return httpx.Client(transport=httpx.MockTransport(handle)), asked


def _moved(to: str) -> httpx.Response:
    return httpx.Response(302, headers={"location": to})


def test_download_follows_redirects_one_hop_at_a_time() -> None:
    client, asked = _hops({URL: _moved("https://cdn.example.com/p.zip"),
                           "https://cdn.example.com/p.zip": httpx.Response(200, content=PACKAGE)})
    assert library.download(URL, private=webpolicy.private, client=client) == PACKAGE
    assert asked == [URL, "https://cdn.example.com/p.zip"]


@pytest.mark.parametrize("target", ["http://example.com/p.zip", "https://192.168.1.1/p.zip",
                                    "https://127.0.0.1/p.zip"])
def test_download_redirect_stays_https_and_off_the_home_network(target: str) -> None:
    """Errore J2-1: ogni passo di un redirect resta https e fuori dalla rete di casa (prima li seguiva httpx)."""
    client, asked = _hops({URL: _moved(target), target: httpx.Response(200, content=PACKAGE)})
    with pytest.raises(plugin_install.PluginError):
        library.download(URL, private=webpolicy.private, client=client)
    assert asked == [URL]


@pytest.mark.parametrize("location", ["https://[::1/p.zip", "https://xn--/p.zip", "https:///p.zip",
                                      "https://example.com:99999/p.zip"])
def test_download_malformed_redirect_is_a_plugin_error(location: str) -> None:
    """Un `Location` malformato è un errore del pacchetto (422 dalla rotta), non un errore interno (500)."""
    client, _ = _hops({URL: _moved(location)})
    with pytest.raises(plugin_install.PluginError):
        library.download(URL, private=lambda url: False, client=client)


def test_download_too_many_redirects() -> None:
    client, _ = _hops({URL: _moved(URL)})
    with pytest.raises(plugin_install.PluginError):
        library.download(URL, private=webpolicy.private, client=client)
