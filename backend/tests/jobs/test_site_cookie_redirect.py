"""«Impara un sito» (F56): i cookie dell'accesso non arrivano mai a un host diverso, nemmeno dopo un redirect.
Due server finti: 127.0.0.1 (il sito) rimanda a localhost (un altro host). Dati finti."""

import http.server
import threading
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from sqlmodel import Session

from searchjob.jobs import site_learn_run, site_session, webpolicy
from searchjob.jobs.sources import jsonld, recipe_page

SID = "sessione-segreta-redirect-0123456789"
seen: dict[str, list[str | None]] = {"site": [], "other": []}


def _server(name: str, target: Callable[[], str] | None) -> Iterator[int]:
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            seen[name].append(self.headers.get("Cookie"))
            if target is not None:
                self.send_response(302)
                self.send_header("Location", target())
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            data = b"<html><body>arrivato</body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd.server_address[1]
    httpd.shutdown()


@pytest.fixture(scope="module")
def other() -> Iterator[int]:
    yield from _server("other", None)


@pytest.fixture(scope="module")
def site(other: int) -> Iterator[str]:
    for port in _server("site", lambda: f"http://localhost:{other}/arrivo"):
        yield f"http://127.0.0.1:{port}"


@pytest.fixture(autouse=True)
def quiet(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(webpolicy, "private", lambda url: False)  # i server finti sono in locale
    monkeypatch.setattr(jsonld.limiter, "wait", lambda url: None)
    seen["site"].clear()
    seen["other"].clear()


COOKIES = [{"name": "sid", "value": SID, "domain": "127.0.0.1", "path": "/"},
           {"name": "senza", "value": "dominio-0123456789", "path": "/"}]


def test_cookie_without_domain_is_never_sent() -> None:
    assert site_session.for_url(COOKIES, "http://127.0.0.1/x") == {"sid": SID}
    assert site_session.for_url(COOKIES, "https://altro.it/x") == {}


def test_adapter_redirect_to_other_host_gets_no_cookie(site: str) -> None:
    assert "arrivato" in recipe_page._fetch_logged(f"{site}/vai", COOKIES, {}, False, None)
    assert seen["site"] == [f"sid={SID}"] and seen["other"] == [None]


def test_learning_redirect_to_other_host_gets_no_cookie(site: str, db: Session) -> None:
    assert "arrivato" in site_learn_run._fetch_with_cookies(db, COOKIES)(f"{site}/vai")
    assert seen["site"] == [f"sid={SID}"] and seen["other"] == [None]
