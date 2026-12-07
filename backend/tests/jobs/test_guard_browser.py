"""Ogni passo di ogni redirect ripassa dal filtro del browser (errore J2-1), con Chromium vero su un sito finto in
locale. Il sito è su 127.0.0.1; la «rete di casa» è lo stesso server chiamato `localhost`: nel test `private` vieta
solo quel nome e il server registra l'intestazione Host, così si vede se una richiesta è arrivata alla meta vietata.
Marcato «browser»: gira in check.sh e in CI, non in quick.sh."""

import contextlib
import http.server
import socket
import threading
from collections.abc import Iterator
from typing import Any

import pytest

from searchjob.applications.forms import run as form_run
from searchjob.applications.forms.fields import FillPlan
from searchjob.core.browser import launch_chromium, new_page
from searchjob.jobs import render, webpolicy
from searchjob.jobs.sources import jsonld

pytestmark = pytest.mark.browser

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Lavora con noi</title></head><body>
<div id="esito"></div>
<iframe src="/via/cornice"></iframe>
<script src="/via/script"></script>
<script src="/bene/script"></script>
<script>
fetch("/via/dati").catch(() => {});
fetch("/bene/dati").then(r => r.json()).then(d => {
  document.getElementById("esito").insertAdjacentHTML("beforeend", "<p>" + d.offerta + "</p>");
});
const ws = new WebSocket("ws://localhost:" + location.port + "/presa");  // aperta, rifiutata o chiusa: segnata
ws.onopen = ws.onerror = ws.onclose = () => { document.body.dataset.presa = "1"; };
</script></body></html>"""

FORM = """<!doctype html><html><head><meta charset="utf-8"></head><body><h1>Candidati</h1>
<form method="post" action="{action}"><label for=n>Nota</label><input id=n name=nota>
<button type=submit>Invia candidatura</button></form></body></html>"""

POPUPS = """<!doctype html><html><head><meta charset="utf-8"></head><body>
<form id="cieco" method="post" target="_blank" action="http://localhost:{port}/router/azione">
<input name="dns" value="1"></form>
<script>
window.open("http://localhost:{port}/router/finestra");
document.getElementById("cieco").submit();
</script></body></html>"""


class _Site(http.server.BaseHTTPRequestHandler):
    asked: list[str] = []

    def log_message(self, *args: object) -> None:
        pass

    def _send(self, status: int, body: bytes = b"", ctype: str = "text/html; charset=utf-8",
              location: str | None = None) -> None:
        self.send_response(status)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(body)))
        if location:
            self.send_header("location", location)
        self.end_headers()
        self.wfile.write(body)

    def _home(self, path: str) -> str:
        return f"http://localhost:{self.server.server_address[1]}{path}"

    def do_GET(self) -> None:  # noqa: N802 - nome di http.server
        name = (self.headers.get("host") or "").rsplit(":", 1)[0]
        self.asked.append(f"{name} GET {self.path}")
        if name == "localhost":
            self._send(200, b"<p>dati della rete di casa</p>")
        elif self.path == "/robots.txt":
            self._send(200, b"User-agent: *\nAllow: /\n", "text/plain")
        elif self.path == "/lavora":
            self._send(200, PAGE.encode())
        elif self.path.startswith("/via/"):
            self._send(302, location=self._home("/segreto" + self.path))
        elif self.path == "/bene/script":
            self._send(301, location="/ok.js")
        elif self.path == "/ok.js":
            self._send(200, b'document.title = "script arrivato";', "text/javascript")
        elif self.path == "/bene/dati":
            self._send(307, location="/dati.json")
        elif self.path == "/dati.json":
            self._send(200, b'{"offerta": "Magazziniere"}', "application/json")
        elif self.path.startswith("/modulo-"):
            self._send(200, FORM.format(action=self.path.replace("/modulo-", "/invia-")).encode())
        elif self.path == "/grazie":
            self._send(200, b"<h1>Grazie, candidatura ricevuta</h1>")
        elif self.path == "/finestre":
            self._send(200, POPUPS.format(port=self.server.server_address[1]).encode())
        else:
            self._send(404)

    def do_POST(self) -> None:  # noqa: N802
        name = (self.headers.get("host") or "").rsplit(":", 1)[0]
        body = self.rfile.read(int(self.headers.get("content-length") or 0)).decode()
        self.asked.append(f"{name} POST {self.path}" + (f" {body}" if self.path == "/ricevi" else ""))
        if name == "localhost":
            self._send(200, b"<p>dati della rete di casa</p>")
        elif self.path == "/invia-casa":
            self._send(303, location=self._home("/router/azione"))
        elif self.path == "/invia-ripeti":
            self._send(307, location="/ricevi")  # 307: il browser rifà lo stesso invio, con il corpo
        elif self.path == "/ricevi":
            self._send(200, b"<h1>Grazie, candidatura ricevuta</h1>")
        else:
            self._send(303, location="/grazie")


@pytest.fixture()
def site(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setattr(webpolicy, "private", lambda url: webpolicy.host(url) == "localhost")
    monkeypatch.setattr(jsonld, "limiter", jsonld.DomainRateLimiter(0))
    _Site.asked = []
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Site)
    servers = [httpd]
    with contextlib.suppress(OSError):  # `localhost` può risolversi in ::1: stesso sito anche lì, o non si vedrebbe
        servers.append(_V6(("::1", httpd.server_address[1]), _Site))
    for server in servers:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    for server in servers:
        server.shutdown()


class _V6(http.server.ThreadingHTTPServer):
    address_family = socket.AF_INET6


def _home(asked: list[str]) -> list[str]:
    return [a for a in asked if a.startswith("localhost ")]


@contextlib.contextmanager
def _page() -> Iterator[Any]:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = launch_chromium(p)
        try:
            yield new_page(browser)
        finally:
            browser.close()


def test_frames_scripts_and_fetch_never_reach_the_home_network(site: str) -> None:
    """Senza `on_redirect`, come i moduli prima di J2-bis: con `route.continue_()` Chromium seguiva i redirect di
    iframe, script e fetch verso `localhost` (test rosso prima della correzione). Ora le richieste le scarica il filtro
    un passo alla volta. Il WebSocket qui non prova nulla: una pagina servita da `route.fulfill` non apre connessioni
    verso questa macchina nemmeno senza filtro (errore J2bis-1); lo prova un test con un finto in `test_render.py`."""
    with _page() as page:
        webpolicy.guard_requests(page, f"{site}/lavora")
        page.goto(f"{site}/lavora")
        page.wait_for_load_state("networkidle")
        page.wait_for_function("document.body.dataset.presa === \"1\"")
        title, text = page.title(), page.locator("#esito").inner_text()
    assert _home(_Site.asked) == []  # iframe, script e fetch verso la rete di casa: nessuna richiesta
    assert text == "Magazziniere"  # fetch con un redirect consentito (307): arriva
    assert title == "script arrivato"  # script con un redirect consentito (301): arriva


def test_popups_never_reach_the_home_network(site: str) -> None:
    """`page.route` non vale per le finestre aperte dalla pagina: `window.open` e un modulo con target=_blank verso la
    rete di casa (richiesta alla cieca al router) non devono partire. SearchJob non usa mai finestre nuove."""
    with _page() as page:
        popups: list[Any] = []
        page.on("popup", lambda popup: popups.append(popup))
        webpolicy.guard_requests(page, f"{site}/finestre")
        page.goto(f"{site}/finestre")
        for _try in range(20):  # le due finestre si aprono dopo il caricamento: si aspetta che ci provino
            if len(popups) >= 2:
                break
            page.wait_for_timeout(100)
        for popup in popups:
            with contextlib.suppress(Exception):
                popup.wait_for_load_state(timeout=3000)
    assert len(popups) == 2  # la pagina ha provato davvero ad aprirle
    assert _home(_Site.asked) == []


def test_rendered_page_keeps_subresources_off_the_home_network(site: str) -> None:
    out = render.render_page(f"{site}/lavora")
    assert out.reason == "" and "<p>Magazziniere</p>" in out.html
    assert _home(_Site.asked) == []


def _fill(site: str, path: str) -> tuple[Any, str]:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = launch_chromium(p)
        try:
            page = new_page(browser)
            try:
                result = form_run.open_and_fill(page, f"{site}{path}", lambda fields: FillPlan(), files={},
                                                submit=True, before_submit=lambda filled: None)
            except webpolicy.ForbiddenRedirect as exc:
                return exc, page.url
            return result, page.url
        finally:
            browser.close()


def test_form_submit_redirect_to_the_home_network_is_refused(site: str) -> None:
    outcome, _ = _fill(site, "/modulo-casa")
    assert "127.0.0.1 POST /invia-casa" in _Site.asked
    assert _home(_Site.asked) == []
    assert isinstance(outcome, webpolicy.ForbiddenRedirect) or outcome.status != "inviata"


def test_form_submit_redirect_allowed_lands_on_the_right_page(site: str) -> None:
    outcome, url = _fill(site, "/modulo-bene")
    assert outcome.status == "inviata", outcome.reason
    assert url == f"{site}/grazie"  # la pagina finale ha il suo indirizzo (link relativi e passi successivi giusti)
    assert _Site.asked.count("127.0.0.1 POST /invia-bene") == 1  # inviata una volta sola


def test_form_submit_with_307_sends_the_same_data_again(site: str) -> None:
    outcome, _ = _fill(site, "/modulo-ripeti")
    assert outcome.status == "inviata", outcome.reason
    assert "127.0.0.1 POST /ricevi nota=" in _Site.asked and _home(_Site.asked) == []
