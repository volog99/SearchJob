"""Segnali di pagina e di richiesta su pagine finte vere (spec dell'invio automatico §13 «Esito»): una pagina per
variante (2xx, 302, GraphQL 200 con `errors`, analytics in parallelo), servite in locale. Nessun sito reale."""

import http.server
import json
import threading
from collections.abc import Iterator
from typing import Any

import pytest

from searchjob.applications.forms import captcha
from searchjob.applications.forms.agent import _blocker
from searchjob.applications.forms.outcome import (
    Evidence,
    RequestWatch,
    page_signal,
    verdict,
)

pytestmark = pytest.mark.browser

_FORM = """<!doctype html><html><head><meta charset="utf-8"><title>Candidati</title></head><body>
<h1>Candidati: Magazziniere</h1><p id="out"></p>{form}
<script>{script}</script></body></html>"""
_FETCH_FORM = '<form><input name="nome" value="Lucia"><button type="submit">Invia</button></form>'
_SUBMIT = """document.querySelector("form").addEventListener("submit", async e => {{
  e.preventDefault();
  {before}
  const r = await fetch("{url}", {{method: "POST", headers: {{"content-type": "application/json"}},
                                  body: JSON.stringify({{nome: "Lucia"}})}});
  const data = await r.json();
  document.querySelector("#out").textContent = data.errors ? "Controlla i campi evidenziati" : "Grazie! La tua candidatura è stata inviata.";
}});"""
PAGES = {
    "/ok": _FORM.format(form=_FETCH_FORM, script=_SUBMIT.format(before="", url="/api/candidature")),
    "/graphql-errori": _FORM.format(form=_FETCH_FORM, script=_SUBMIT.format(before="", url="/graphql")),
    "/analytics": _FORM.format(form=_FETCH_FORM, script=_SUBMIT.format(
        before='navigator.sendBeacon("/beacon", "x"); await fetch("/analytics/collect", {method: "POST"});',
        url="/api/candidature")),
    "/redirect": _FORM.format(form='<form method="post" action="/invia"><input name="nome" value="Lucia">'
                                   '<button type="submit">Invia</button></form>', script=""),
    "/grazie": "<!doctype html><html><body><h1>Candidatura ricevuta</h1></body></html>",
    # reCAPTCHA v3: nessuna sfida a vista, il sito rifiuta dopo il clic per il punteggio basso
    "/v3-rifiuto": _FORM.format(form='<script src="/recaptcha/api.js?render=6Lc_finta"></script>' + _FETCH_FORM,
                                script=_SUBMIT.format(before="", url="/api/rifiuta")),
}
POSTS = {"/api/candidature": (201, {"id": 7}), "/graphql": (200, {"data": None, "errors": [{"message": "nome"}]}),
         "/api/rifiuta": (403, {"errors": [{"message": "punteggio"}]}),
         "/analytics/collect": (204, None), "/beacon": (204, None)}


class _Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args: Any) -> None:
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

    def do_GET(self) -> None:
        page = PAGES.get(self.path)
        self._send(200, page.encode()) if page else self._send(404)

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("content-length") or 0))
        if self.path == "/invia":
            return self._send(302, location="/grazie")
        status, data = POSTS.get(self.path, (404, None))
        if data is None:
            return self._send(status)
        return self._send(status, json.dumps(data).encode(), "application/json")


@pytest.fixture(scope="module")
def site() -> Iterator[str]:
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def _submit(browser: Any, url: str, wait_text: str) -> tuple[bool, RequestWatch]:
    page = browser.new_page()
    try:
        page.goto(url)
        before_text, before_url = page.locator("body").inner_text(), page.url
        with RequestWatch(page, page.url) as watch:
            page.get_by_role("button", name="Invia").click()
            page.get_by_text(wait_text).wait_for()
        return page_signal(before_text, page.locator("body").inner_text(), before_url, page.url), watch
    finally:
        page.close()


def test_fetch_2xx_with_thank_you_text_is_confirmed(browser: Any, site: str) -> None:
    seen, watch = _submit(browser, f"{site}/ok", "Grazie!")
    assert seen and watch.signal and watch.found is not None and watch.found.status == 201
    assert watch.found.url_model == f"{site}/api/candidature"
    assert verdict(Evidence(page=seen, request=watch.signal, email=None)) == "confermata"


def test_form_post_with_302_to_a_thank_you_page_is_confirmed(browser: Any, site: str) -> None:
    seen, watch = _submit(browser, f"{site}/redirect", "Candidatura ricevuta")
    assert seen and watch.found is not None and watch.found.status == 302 and watch.signal
    assert verdict(Evidence(page=seen, request=watch.signal, email=None)) == "confermata"


def test_graphql_200_with_errors_is_not_a_request_signal(browser: Any, site: str) -> None:
    seen, watch = _submit(browser, f"{site}/graphql-errori", "Controlla i campi")
    assert not seen and watch.found is not None and watch.found.status == 200 and not watch.signal
    assert verdict(Evidence(page=seen, request=watch.signal, email=None)) == "incerto"


def test_recaptcha_v3_sends_normally_and_a_rejection_is_uncertain(browser: Any, site: str) -> None:
    """v3 non ferma il modulo (nessuna sfida a vista); il sito rifiuta dopo il clic: esito «incerto», si chiede al
    capo. Il «mai un secondo tentativo automatico» sta nella seconda parte di I8 (`forms/run.py`)."""
    page = browser.new_page()
    try:
        page.goto(f"{site}/v3-rifiuto")
        assert captcha.detect(page) is None and _blocker(page) is None
    finally:
        page.close()
    seen, watch = _submit(browser, f"{site}/v3-rifiuto", "Controlla i campi")
    assert not seen and watch.found is not None and watch.found.status == 403 and not watch.signal
    assert verdict(Evidence(page=seen, request=watch.signal, email=None)) == "incerto"


def test_analytics_in_parallel_do_not_take_the_place_of_the_real_request(browser: Any, site: str) -> None:
    seen, watch = _submit(browser, f"{site}/analytics", "Grazie!")
    assert seen and watch.signal and watch.found is not None
    assert watch.found.url_model == f"{site}/api/candidature" and watch.found.status == 201
