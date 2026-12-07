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


MORE = """<!doctype html><html><head><meta charset="utf-8"><title>Offerte</title></head><body>
<ul id="lista"><li><a href="/lavoro/0">Offerta 0</a></li></ul>
<button id="altri" onclick="carica()">Carica altri annunci</button>
<script>
let pagina = 0;
function carica() {
  fetch("/api/altri?pagina=" + (++pagina)).then(r => r.json()).then(d => {
    for (const j of d.jobs) document.getElementById("lista").insertAdjacentHTML("beforeend",
      `<li><a href="${j.url}">${j.title}</a></li>`);
  });
}
</script></body></html>"""
SCROLL = """<!doctype html><html><head><meta charset="utf-8"><title>Offerte</title></head><body>
<div id="lista"></div>
<script>
let pagina = 0, caricando = false;
function carica() {
  if (caricando || pagina >= 3) return;
  caricando = true;
  fetch("/api/altri?pagina=" + (++pagina)).then(r => r.json()).then(d => {
    for (const j of d.jobs) document.getElementById("lista").insertAdjacentHTML("beforeend",
      `<p style="height:900px"><a href="${j.url}">${j.title}</a></p>`);
    caricando = false;
  });
}
carica();
window.addEventListener("scroll", () => {
  if (window.innerHeight + window.scrollY >= document.body.scrollHeight - 50) carica();
});
</script></body></html>"""
VIA = """<!doctype html><html><head><meta charset="utf-8"><title>Offerte</title></head><body>
<ul><li><a href="/lavoro/0">Offerta 0</a></li></ul>
<form action="/privato/altri" method="get"><button type="submit">Mostra altri</button></form>
</body></html>"""

POSTA = """<!doctype html><html><head><meta charset="utf-8"><title>Offerte</title></head><body>
<ul><li><a href="/lavoro/0">Offerta 0</a></li></ul>
<form method="post" action="/altri"><input type="hidden" name="pagina" value="2"></form>
<button type="button" onclick="document.forms[0].submit()">Mostra altri</button>
</body></html>"""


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
        elif self.path in ("/piu", "/scorri", "/via", "/posta"):
            page = {"/piu": MORE, "/scorri": SCROLL, "/via": VIA, "/posta": POSTA}[self.path]
            self._send(200, page.encode(), "text/html; charset=utf-8")
        elif self.path.startswith("/api/altri"):
            n = int(self.path.rsplit("=", 1)[1])
            jobs = [{"title": f"Offerta {n}-{i}", "url": f"/lavoro/{n}-{i}"} for i in range(2)] if n <= 30 else []
            self._send(200, json.dumps({"jobs": jobs}).encode(), "application/json")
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


@pytest.mark.usefixtures("robots_on")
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
    # ritmo su ogni passo; l'ultimo è uno scorrimento (J4): la locandina alta 1200 px allunga la pagina
    assert waited == ["/robots.txt", "/vai-bene", "/ancora", "/lavora", "/lavora"]
    assert _Site.asked.count("/lavora") == 1  # nessuna pagina scaricata due volte


def test_compressed_page_and_json(site: str) -> None:
    """Pagina e JSON compressi: il browser riceve la pagina giusta (niente doppia decompressione) e il JSON dello
    stesso sito si legge con la dimensione decompressa misurata dal browser."""
    out = render.render_page(f"{site}/compressa")
    assert out.reason == "" and "<li>Magazziniere</li>" in out.html
    assert sorted(j.title for j in render.jobs(out, f"{site}/compressa", "recipe_page")) == [
        "Autista", "Cuoco", "Magazziniere"]


def test_load_more_button_clicked_with_a_cap_and_rhythm(site: str, monkeypatch: pytest.MonkeyPatch) -> None:
    waited: list[str] = []

    class _Rhythm(jsonld.DomainRateLimiter):
        def wait(self, url: str) -> None:
            waited.append(url.removeprefix(site))

    monkeypatch.setattr(jsonld, "limiter", _Rhythm(0))
    monkeypatch.setattr(render, "MORE_STEPS", 3)
    out = render.render_page(f"{site}/piu")
    assert out.reason == ""
    assert "Offerta 3-1" in out.html and "Offerta 4-0" not in out.html  # tre clic, non di più
    assert [p for p in _Site.asked if p.startswith("/api/altri")] == [f"/api/altri?pagina={n}" for n in (1, 2, 3)]
    assert waited.count("/piu") == 1 + 3  # ritmo per dominio sulla pagina e su ogni passo


def test_infinite_scroll_until_nothing_new(site: str) -> None:
    out = render.render_page(f"{site}/scorri")
    assert out.reason == "" and "Offerta 3-1" in out.html
    assert "/api/altri?pagina=4" not in _Site.asked  # la pagina smette di caricare: lo scorrimento si ferma


@pytest.mark.usefixtures("robots_on")
def test_load_more_that_leaves_the_page_obeys_robots_and_keeps_the_page(site: str) -> None:
    out = render.render_page(f"{site}/via")
    assert out.reason == "" and "Offerta 0" in out.html
    assert not any(p.startswith("/privato") for p in _Site.asked)  # robots.txt vale anche per i passi


def test_load_more_never_posts_a_form_to_the_site(site: str) -> None:
    """Un «mostra altri» che invia un modulo in POST allo stesso sito: il filtro lo lascerebbe passare, i passi no."""
    out = render.render_page(f"{site}/posta")
    assert out.reason == "" and "Offerta 0" in out.html
    assert "POST /altri" not in _Site.asked
