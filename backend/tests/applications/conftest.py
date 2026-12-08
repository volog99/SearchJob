"""Finto ATS locale e browser condivisi dai test dei form."""

import functools
import http.server
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from searchjob.core.browser import launch_chromium

FORMS = Path(__file__).parents[1] / "fixtures" / "forms"


class _Ats(http.server.SimpleHTTPRequestHandler):
    """Pagine dei moduli; una POST a `api/jobs/…/applications` riesce (201 con JSON), ogni altra POST no (501)."""

    def log_message(self, *args: Any) -> None:
        pass

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("content-length") or 0))
        if "/api/jobs/" not in self.path or not self.path.endswith("/applications"):
            return self.send_error(501)
        body = b'{"id": 7}'
        self.send_response(201)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return None


@pytest.fixture(scope="session")
def server() -> Iterator[str]:
    handler = functools.partial(_Ats, directory=str(FORMS))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture(scope="module")  # chiuso a fine modulo: un'altra istanza sync di Playwright non può convivere
def browser() -> Iterator[Any]:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = launch_chromium(p)
        yield b
        b.close()




@pytest.fixture()
def auto_send_on(db: Any, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """«Da solo» come dopo I11: tutti i pezzi registrati e l'interruttore acceso dal capo (di serie è spento)."""
    from searchjob.applications import gate
    from searchjob.settings.service import update_settings

    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)
    update_settings(db, {"auto_apply": True}, log=False)
    yield
    update_settings(db, {"auto_apply": None}, log=False)
