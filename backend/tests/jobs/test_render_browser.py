"""`render_page` con Chromium vero su un sito finto servito in locale (spec js-formati §10): risposte GET e POST lette
nella sessione, immagini non scaricate, stato JavaScript, robots.txt anche dopo un redirect. Marcato «browser»: gira
in check.sh e in CI, non in quick.sh."""

import gzip
import http.server
import json
import threading
from collections.abc import Iterator

import pytest

from searchjob.core.config import settings
from searchjob.jobs import manual, render
from searchjob.jobs.sources import jsonld

pytestmark = pytest.mark.browser

JOBS = [{"title": "Magazziniere", "url": "/lavoro/1"}]
PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Lavora con noi</title></head><body>
<div id="root"></div><img src="/locandina.png" width="900" height="1200">
<script>
window.__NUXT__ = {data: {offerte: [{title: "Cuoco", url: "/lavoro/2"}]}};
Promise.all([
  fetch("/api/offerte").then(r => r.json()),
  fetch("/api/cerca", {method: "POST", headers: {"content-type": "application/json"}, body: "{}"}).then(r => r.json()),
]).then(([a, b]) => {
  document.getElementById("root").innerHTML = "<ul>" + a.jobs.concat(b.hits).map(j => "<li>" + j.title + "</li>")
    .join("") + "</ul>";
});
</script></body></html>"""


class _Site(http.server.BaseHTTPRequestHandler):
    asked: list[str] = []
    agents: set[str] = set()

    def log_message(self, *args: object) -> None:
        pass

    def _send(self, status: int, body: bytes, ctype: str, extra: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(body)))
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - nome di http.server
        self.asked.append(self.path)
        self.agents.add(self.headers.get("user-agent", ""))
        if self.path == "/robots.txt":
            self._send(200, b"User-agent: *\nDisallow: /privato\n", "text/plain")
        elif self.path in ("/lavora", "/privato/offerte"):
            self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        elif self.path == "/vai":
            self._send(302, b"", "text/html", {"location": "/privato/offerte"})
        elif self.path in ("/vai-bene", "/ancora"):
            self._send(301, b"", "text/html", {"location": "/ancora" if self.path == "/vai-bene" else "/lavora"})
        elif self.path == "/compressa":
            self._send(200, gzip.compress(PAGE.encode()), "text/html; charset=utf-8", {"content-encoding": "gzip"})
        elif self.path == "/api/offerte":
            body = json.dumps({"jobs": JOBS}).encode()
            if "gzip" in (self.headers.get("accept-encoding") or ""):
                self._send(200, gzip.compress(body), "application/json", {"content-encoding": "gzip"})
            else:
                self._send(200, body, "application/json")
        else:
            self._send(404, b"", "text/plain")

    def do_POST(self) -> None:  # noqa: N802
        self.asked.append(f"POST {self.path}")
        length = int(self.headers.get("content-length") or 0)
        self.rfile.read(length)
        self._send(200, json.dumps({"hits": [{"title": "Autista", "url": "/lavoro/3"}]}).encode(), "application/json")


@pytest.fixture()
def site(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setattr(settings, "ALLOW_PRIVATE_URLS", True)  # il sito finto è su 127.0.0.1
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    _Site.asked, _Site.agents = [], set()
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Site)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_rendered_page_gives_dom_json_and_state(site: str) -> None:
    out = render.render_page(f"{site}/lavora")
    assert out.reason == "" and out.status == 200
    assert "<li>Magazziniere</li>" in out.html and "<li>Autista</li>" in out.html
    assert sorted(c.method for c in out.json_responses) == ["GET", "POST"]
    assert "__NUXT__" in out.state
    assert sorted(j.title for j in render.jobs(out, f"{site}/lavora", "recipe_page")) == [
        "Autista", "Cuoco", "Magazziniere"]
    assert "/locandina.png" not in _Site.asked  # immagini non scaricate
    assert _Site.agents == {manual.USER_AGENT}  # user agent onesto su pagina, robots.txt e richieste della pagina


def test_robots_checked_after_a_redirect(site: str) -> None:
    with pytest.raises(manual.RobotsDisallowed):
        render.render_page(f"{site}/vai")
    assert "/privato/offerte" not in _Site.asked


def test_allowed_redirects_are_followed_one_hop_at_a_time(site: str, monkeypatch: pytest.MonkeyPatch) -> None:
    waited: list[str] = []

    class _Rhythm(jsonld.DomainRateLimiter):
        def wait(self, url: str) -> None:
            waited.append(url.removeprefix(site))

    monkeypatch.setattr(jsonld, "limiter", _Rhythm(0))
    out = render.render_page(f"{site}/vai-bene")
    assert out.reason == "" and "<li>Magazziniere</li>" in out.html
    assert waited == ["/robots.txt", "/vai-bene", "/ancora", "/lavora"]  # ritmo su ogni passo
    assert _Site.asked.count("/lavora") == 1  # nessuna pagina scaricata due volte


def test_compressed_page_and_json(site: str) -> None:
    """Pagina e JSON compressi: il browser riceve la pagina giusta (niente doppia decompressione) e il JSON dello
    stesso sito si legge con la dimensione decompressa misurata dal browser."""
    out = render.render_page(f"{site}/compressa")
    assert out.reason == "" and "<li>Magazziniere</li>" in out.html
    assert sorted(j.title for j in render.jobs(out, f"{site}/compressa", "recipe_page")) == [
        "Autista", "Cuoco", "Magazziniere"]
