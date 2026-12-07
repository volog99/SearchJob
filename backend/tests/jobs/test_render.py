"""Lettura col browser (spec js-formati §4): `render.render_page` con un browser finto, nessuna rete e nessun Chromium.
Robots e ritmo sulle navigazioni, tetti di byte, media bloccati, anti-bot, risposte GET e POST lette nella sessione,
stato JavaScript, tetto di pagine per giro."""

import contextlib
import json
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Error as PlaywrightError
from sqlmodel import Session

from searchjob.core.config import settings
from searchjob.jobs import limits, manual, render, webpolicy
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.base import SourceDeferred
from searchjob.jobs.sources.jsonld import DomainRateLimiter
from searchjob.settings.service import update_settings

URL = "https://ditta-finta.it/lavora-con-noi"
JOBS = [{"title": "Magazziniere", "url": "/lavoro/1"}, {"title": "Cuoco", "url": "/lavoro/2"}]
HTML = '<html><head><meta charset="utf-8"></head><body><h1>Lavora con noi</h1></body></html>'


class _Request:
    def __init__(self, url: str, *, kind: str = "fetch", navigation: bool = False, method: str = "GET",
                 headers: dict[str, str] | None = None, size: int = 0) -> None:
        self.url, self.resource_type, self.method = url, kind, method
        self.navigation, self.frame, self.headers, self.size = navigation, "main", headers or {}, size

    def is_navigation_request(self) -> bool:
        return self.navigation

    def all_headers(self) -> dict[str, str]:
        return self.headers

    def sizes(self) -> dict[str, int]:
        return {"responseBodySize": self.size}


class _Route:
    def __init__(self, request: _Request, chain: dict[str, str], handlers: list[Any] | None = None) -> None:
        self.request, self.outcome, self.chain = request, "", chain
        self.handlers = list(handlers or [])

    def next(self) -> None:
        """Come Playwright: l'ultima regola registrata decide per prima, `fallback` passa alla precedente."""
        self.handlers.pop()(self)

    def fallback(self) -> None:
        self.next()

    def continue_(self) -> None:
        self.outcome = "continue"

    def fetch(self, max_redirects: int | None = None, url: str | None = None, **_: Any) -> SimpleNamespace:
        assert max_redirects == 0  # i redirect si seguono a mano, un passo alla volta
        target = self.chain.get(url or self.request.url)
        return SimpleNamespace(status=302, headers={"location": target}) if target else SimpleNamespace(
            status=200, headers={"content-type": "text/html"}, body=lambda: HTML.encode())

    def fulfill(self, **kwargs: Any) -> None:
        self.outcome = "continue"

    def abort(self, reason: str = "failed") -> None:
        self.outcome = "abort"


class _Response:
    def __init__(self, url: str, body: bytes, *, ctype: str = "application/json", length: int | None = -1,
                 method: str = "GET", headers: dict[str, str] | None = None, status: int = 200,
                 encoding: str = "") -> None:
        self.url, self.status, self._body, self.read = url, status, body, False
        declared = len(body) if length == -1 else length
        self.headers = {"content-type": ctype, **({"content-length": str(declared)} if declared is not None else {}),
                        **({"content-encoding": encoding} if encoding else {})}
        self.request = _Request(url, method=method, headers=headers, size=len(body))

    def body(self) -> bytes:
        self.read = True
        return self._body


class _Page:
    main_frame = "main"
    url = URL

    def __init__(self, site: _Site) -> None:
        self.site, self.handler, self.listeners = site, None, []

    def set_extra_http_headers(self, headers: dict[str, str]) -> None:
        self.site.log.append(f"ua:{headers.get('User-Agent')}")

    def set_default_timeout(self, ms: float) -> None:
        pass

    def route_web_socket(self, pattern: Any, handler: Any) -> None:
        self.socket = handler

    @property
    def context(self) -> SimpleNamespace:  # regole per le finestre aperte dalla pagina: provate su Chromium vero
        return SimpleNamespace(route=lambda *a: None, route_web_socket=lambda *a: None)

    def route(self, pattern: str, handler: Any) -> None:
        self.handler = self.handler or handler  # la prima: quella di `guard_requests`
        self.site.handlers.append(handler)

    def on(self, event: str, callback: Any) -> None:
        if event == "response":
            self.listeners.append(callback)
        else:
            self.site.events.setdefault(event, []).append(callback)

    # «carica altri» e scorrimento (J4): pulsante, rotellina, attese e misure della pagina
    def get_by_role(self, role: str, name: Any = None) -> _Button:
        return _Button(self, role == "button" and bool(self.site.button) and bool(name.search(self.site.button)))

    @property
    def mouse(self) -> SimpleNamespace:
        return SimpleNamespace(wheel=lambda dx, dy: self.step("scroll"))

    def wait_for_timeout(self, ms: float) -> None:
        self.site.clock[0] += ms / 1000

    def step(self, kind: str) -> None:
        self.site.log.append(kind)
        if self.site.on_step is not None:
            self.site.on_step(self, kind)

    def request(self, url: str, *, navigation: bool = False, method: str = "GET") -> str:
        """Richiesta fatta dalla pagina dopo un passo: passa dal filtro come le altre."""
        kind = "document" if navigation else "fetch"
        for callback in self.site.events.get("request", []):
            callback(_Request(url, kind=kind, method=method))
        return self._send(_Request(url, kind=kind, navigation=navigation, method=method))

    def _send(self, request: _Request) -> str:
        route = _Route(request, self.site.chain, self.site.handlers)
        route.next()
        self.site.routed.append((request.url, route.outcome))
        return route.outcome

    def goto(self, url: str, **kwargs: Any) -> _Response:
        self.site.log.append("goto")
        self.site.timeouts.append(kwargs.get("timeout"))
        self.site.clock[0] += self.site.goto_seconds
        if self._send(_Request(url, kind="document", navigation=True)) == "abort":
            raise PlaywrightError("net::ERR_BLOCKED_BY_CLIENT")
        if url in self.site.chain:
            return _Response(url, b"", ctype="text/html")  # passo di redirect: pagina vuota, si riparte dalla meta
        if self.site.goto_error:
            raise PlaywrightError(self.site.goto_error)
        for request in self.site.assets:
            self._send(request)
        for response in self.site.responses:
            if self._send(response.request) == "continue":
                for callback in self.listeners:
                    callback(response)
        return self.site.main

    def wait_for_load_state(self, state: str, **kwargs: Any) -> None:
        if self.site.idle_error:
            raise PlaywrightError("Timeout 30000ms exceeded")

    def content(self) -> str:
        return self.site.html

    def evaluate(self, script: str, args: Any = None) -> Any:
        if "__searchjobKeep" in script:  # segno sulla pagina e misure: [stessa pagina, link, altezza, finestra, y]
            return [self.site.keep, self.site.links, self.site.height, 800, 0]
        if "getEntriesByType" in script:
            return self.site.perf  # [indirizzo, byte decompressi] dalla Resource Timing del browser
        return self.site.state


class _Site:
    def __init__(self) -> None:
        self.log: list[str] = []
        self.routed: list[tuple[str, str]] = []
        self.html, self.state, self.chain = HTML, {}, {}  # type: ignore[var-annotated]
        self.assets = [_Request("https://ditta-finta.it/logo.png", kind="image"),
                       _Request("https://ditta-finta.it/font.woff2", kind="font"),
                       _Request("https://ditta-finta.it/app.js", kind="script")]
        self.responses: list[_Response] = []
        self.main = _Response(URL, HTML.encode(), ctype="text/html")
        self.goto_error, self.idle_error = "", False
        self.perf: list[list[Any]] = []
        self.timeouts: list[Any] = []
        self.clock, self.goto_seconds = [0.0], 0.0
        self.launched = 0
        self.events: dict[str, list[Any]] = {}
        self.button, self.on_step = "", None  # type: ignore[var-annotated]
        self.keep, self.links, self.height = True, 3, 600  # pagina corta: niente da scorrere
        self.handlers: list[Any] = []
        self.post_submit = False  # il pulsante invia un modulo in POST


class _Button:
    def __init__(self, page: _Page, present: bool) -> None:
        self.page, self.present = page, present

    def count(self) -> int:
        return int(self.present)

    @property
    def first(self) -> _Button:
        return self

    def is_visible(self) -> bool:
        return True

    def is_enabled(self) -> bool:
        return True

    def evaluate(self, script: str) -> bool:
        return self.page.site.post_submit  # True: il pulsante invia un modulo in POST

    def click(self, **kwargs: Any) -> None:
        self.page.step("click")


class _Browser:
    def __init__(self, site: _Site) -> None:
        self.site = site

    def new_page(self, **options: Any) -> _Page:
        self.site.log.append(f"page:{options.get('service_workers')}:{options.get('accept_downloads')}")
        return _Page(self.site)

    def close(self) -> None:
        self.site.log.append("close")


def _robots(text: str) -> httpx.Client:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=text)
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(answer))


@pytest.fixture()
def site(monkeypatch: pytest.MonkeyPatch) -> _Site:
    import playwright.sync_api

    from searchjob.core import browser

    fake = _Site()

    def launch(p: Any) -> _Browser:
        fake.launched += 1
        return _Browser(fake)

    monkeypatch.setattr(playwright.sync_api, "sync_playwright", lambda: contextlib.nullcontext(object()))
    monkeypatch.setattr(browser, "launch_chromium", launch)
    monkeypatch.setattr(jsonld, "limiter", DomainRateLimiter(0))
    return fake


def _render(**kwargs: Any) -> render.Rendered:
    with _robots("User-agent: *\nDisallow: /privato") as client:
        return render.render_page(URL, client=client, **kwargs)


def test_safe_page_honest_agent_and_browser_closed(site: _Site) -> None:
    out = _render()
    assert out.html == HTML and out.reason == "" and out.status == 200
    assert site.log == ["page:block:False", f"ua:{manual.USER_AGENT}", "goto", "close"]


def test_media_blocked_scripts_pass(site: _Site) -> None:
    _render()
    outcome = dict(site.routed)
    assert outcome["https://ditta-finta.it/logo.png"] == "abort"
    assert outcome["https://ditta-finta.it/font.woff2"] == "abort"
    assert outcome["https://ditta-finta.it/app.js"] == "continue"


@pytest.mark.usefixtures("robots_on")
def test_robots_forbids_start_page_without_opening_the_browser(site: _Site) -> None:
    with _robots("User-agent: *\nDisallow: /") as client, pytest.raises(manual.RobotsDisallowed):
        render.render_page(URL, client=client)
    assert site.launched == 0


@pytest.mark.usefixtures("robots_on")
def test_robots_checked_on_every_navigation(site: _Site) -> None:
    site.chain = {URL: "https://ditta-finta.it/privato/offerte"}
    with pytest.raises(manual.RobotsDisallowed):
        _render()
    assert site.log[-1] == "close"


def test_robots_switch_off_is_respected(site: _Site) -> None:
    site.chain = {URL: "https://ditta-finta.it/privato/offerte"}
    assert _render(lim=limits.Limits(respect_robots=False)).reason == ""


def test_rhythm_on_navigations(site: _Site, monkeypatch: pytest.MonkeyPatch) -> None:
    waited: list[str] = []

    class _Rhythm(DomainRateLimiter):
        def wait(self, url: str) -> None:
            waited.append(url)

    monkeypatch.setattr(jsonld, "limiter", _Rhythm(0))
    site.chain = {URL: "https://ditta-finta.it/offerte"}
    _render()
    # robots.txt, poi la pagina e il redirect; le risorse (immagini, script) non aspettano
    assert waited == ["https://ditta-finta.it/robots.txt", URL, "https://ditta-finta.it/offerte"]


def test_never_read_sites_refused(site: _Site) -> None:
    with pytest.raises(PermissionError):
        render.render_page("https://it.indeed.com/offerte")
    assert site.launched == 0


def test_get_and_post_json_read_inside_the_session(site: _Site) -> None:
    get = _Response("https://ditta-finta.it/api/offerte?q=", json.dumps({"jobs": JOBS}).encode())
    post = _Response("https://search-finto.io/1/indexes/*/queries", json.dumps({"hits": JOBS}).encode(),
                     method="POST", ctype="application/json; charset=utf-8")
    css = _Response("https://ditta-finta.it/stile.css", b"body{}", ctype="text/css")
    site.responses = [get, post, css]
    out = _render()
    assert [(c.method, c.url) for c in out.json_responses] == [("GET", get.url), ("POST", post.url)]
    assert not css.read
    assert [j.title for j in render.jobs(out, URL, "recipe_page")] == ["Magazziniere", "Cuoco"]


def test_byte_caps_checked_before_body(site: _Site, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(render, "RESPONSE_MAX", 1000)
    monkeypatch.setattr(render, "PAGE_MAX", 1500)
    big = _Response("https://ditta-finta.it/api/grande", b"[" + b"1," * 600 + b"1]")
    undeclared = _Response("https://ditta-finta.it/api/senza-lunghezza", b"[" + b"2," * 600 + b"2]", length=None)
    lying = _Response("https://ditta-finta.it/api/bugiarda", b"[" + b"3," * 600 + b"3]", length=10)
    first = _Response("https://ditta-finta.it/api/a", json.dumps({"jobs": JOBS}).encode() + b" " * 800)
    over_total = _Response("https://ditta-finta.it/api/b", json.dumps({"jobs": JOBS}).encode() + b" " * 800)
    site.responses = [big, undeclared, lying, first, over_total]
    out = _render()
    assert not big.read and not undeclared.read and not over_total.read  # scartate prima di `body()`
    assert [c.url for c in out.json_responses] == [first.url]  # la bugiarda è letta ma scartata


def test_protected_page_stops_and_says_so(site: _Site) -> None:
    site.html = ('<html><head><title>Just a moment...</title></head><body>'
                 '<script src="/cdn-cgi/challenge-platform/h/b/orchestrate/jsch/v1"></script></body></html>')
    out = _render()
    assert out.html == "" and "protetto" in out.reason and "Cloudflare" in out.reason
    with _robots("") as client, pytest.raises(render.RenderFailed, match="protetto"):
        render.read_page(URL, None, "recipe_page", client=client)


def test_timeouts(site: _Site) -> None:
    site.idle_error = True  # la rete non si ferma mai: si legge la pagina com'è
    assert _render().html == HTML
    site.goto_error = "Timeout 30000ms exceeded"
    out = _render()
    assert out.html == "" and "tempo" in out.reason and "Timeout" not in out.reason


def test_js_state_and_embedded_data(site: _Site) -> None:
    site.state = {"__NUXT__": json.dumps({"data": {"offerte": JOBS}}), "__APOLLO_STATE__": 5}
    site.html = HTML.replace("</body>", '<script id="__NEXT_DATA__" type="application/json">'
                             f'{json.dumps({"props": {"jobs": [{"title": "Autista", "url": "/lavoro/3"}]}})}</script></body>')
    out = _render()
    assert out.state == {"__NUXT__": site.state["__NUXT__"]}  # solo testo JSON
    titles = [j.title for j in render.jobs(out, URL, "recipe_page", company="Ditta Finta")]
    assert titles == ["Magazziniere", "Cuoco", "Autista"]
    assert render.jobs(out, URL, "recipe_page")[0].url == "https://ditta-finta.it/lavoro/1"


def test_user_tokens_never_used(site: _Site) -> None:
    site.responses = [_Response("https://ditta-finta.it/api/mie", json.dumps({"jobs": JOBS}).encode(),
                                headers={"authorization": "Bearer segreto"})]
    out = _render()
    assert len(out.json_responses) == 1 and render.jobs(out, URL, "recipe_page") == []


def test_round_cap_defers_rendered_pages(site: _Site, db: Session) -> None:
    update_settings(db, {"rendered_pages_per_run": 1})
    try:
        with limits.search_round(db) as rnd:
            _render()
            with pytest.raises(SourceDeferred):
                _render()
            limits.defer("Ditta Finta")
        assert site.launched == 1 and rnd.rendered_used == 1
        assert rnd.note() == "Tetto di 1 pagine lette col browser raggiunto in questo giro: al prossimo giro Ditta Finta"
        update_settings(db, {"rendered_pages_per_run": 0})
        with limits.search_round(db) as rnd, pytest.raises(SourceDeferred):
            _render()
        limits_note = rnd.note()
        assert limits_note is None  # nessuna fonte rinviata ancora: `defer` la aggiunge chi gestisce il giro
        assert "spenta" in rnd.rendered_reason()
    finally:
        update_settings(db, {"rendered_pages_per_run": None})


def test_outside_a_round_there_is_always_room(site: _Site) -> None:
    for _ in range(3):
        _render()
    assert site.launched == 3


def test_local_and_browser_deferrals_in_one_note(db: Session) -> None:
    with limits.search_round(db) as rnd:
        limits.defer("Sito A")
        limits.refuse_render()
        limits.defer("Sito B")
    assert rnd.note() == ("Tetto di 10 pagine lette con il modello locale raggiunto in questo giro: al prossimo giro "
                          "Sito A; Tetto di 10 pagine lette col browser raggiunto in questo giro: al prossimo giro Sito B")


def test_cap_is_in_the_limits_api(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    path = f"{settings.API_V1_STR}/settings/sources-limits"
    try:
        assert client.get(path, headers=superuser_token_headers).json()["rendered_pages_per_run"] == 10
        r = client.put(path, headers=superuser_token_headers, json={"rendered_pages_per_run": 2})
        assert r.status_code == 200 and limits.limits(db).rendered_pages_per_run == 2
        assert client.put(path, headers=superuser_token_headers, json={"rendered_pages_per_run": -1}).status_code == 422
    finally:
        update_settings(db, {"rendered_pages_per_run": None})


def test_guard_without_options_keeps_media_and_skips_robots() -> None:
    """Gli altri chiamanti (moduli di candidatura) restano come prima: niente blocco dei media."""
    page = _Page(_Site())
    webpolicy.guard_requests(page, URL)
    route = _Route(_Request("https://ditta-finta.it/logo.png", kind="image"), {})
    page.handler(route)  # type: ignore[misc]
    assert route.outcome == "continue"


@pytest.mark.parametrize(("url", "connected"), [("ws://192.168.1.10/presa", False), ("ws://127.0.0.1:9000/", False),
                                              ("wss://router-di-casa.it/presa", False),
                                              ("wss://chat-finta.it/presa", True), ("wss://ditta-finta.it/presa", True)])
def test_websockets_to_the_home_network_never_connect(url: str, connected: bool,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    """`page.route` non vede i WebSocket: passano da `route_web_socket`. Su Chromium vero il test non si vede (una
    pagina servita da `route.fulfill` non apre WebSocket verso questa macchina, errore J2bis-1): qui un finto. Gli host
    diversi da quello di partenza passano dal controllo della rete di casa (nome che punta a 192.168…)."""
    names = {"router-di-casa.it": ["192.168.1.1"], "chat-finta.it": ["93.184.215.14"]}
    monkeypatch.setattr(webpolicy, "resolve", lambda name: names.get(name, ["93.184.215.15"]))
    page = _Page(_Site())
    webpolicy.guard_requests(page, URL)
    ws = SimpleNamespace(url=url, connected=False)
    ws.connect_to_server = lambda: setattr(ws, "connected", True)
    page.socket(ws)  # type: ignore[attr-defined]
    assert ws.connected is connected


class _Chain:
    """Route finta per `webpolicy._follow`: ogni `fetch` registra cosa ha chiesto e fa passare `seconds` secondi."""

    def __init__(self, hops: dict[str, str], clock: list[float], seconds: float = 0.0,
                 headers: dict[str, str] | None = None) -> None:
        self.request = _Request("https://ditta-finta.it/script.js", kind="script",
                                headers=headers or {"accept": "*/*"})
        self.hops, self.clock, self.seconds = hops, clock, seconds
        self.asked: list[dict[str, Any]] = []
        self.outcome = ""

    def fetch(self, **kwargs: Any) -> SimpleNamespace:
        self.asked.append(kwargs)
        self.clock[0] += self.seconds
        url = kwargs.get("url") or self.request.url
        if url in self.hops:
            return SimpleNamespace(status=302, headers={"location": self.hops[url]})
        return SimpleNamespace(status=200, headers={"content-type": "text/javascript"})

    def fulfill(self, **kwargs: Any) -> None:
        self.outcome = "fulfill"

    def abort(self, reason: str = "failed") -> None:
        self.outcome = f"abort:{reason}"


def test_follow_has_one_time_cap_per_request(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ogni passo di un redirect aspetta solo il tempo che resta alla richiesta, mai 30 secondi a passo."""
    clock = [0.0]
    monkeypatch.setattr(webpolicy.time, "monotonic", lambda: clock[0])
    base = "https://ditta-finta.it/"
    route = _Chain({base + "script.js": base + "a.js", base + "a.js": base + "b.js"}, clock, seconds=20)
    webpolicy._follow(route, lambda url: True)
    assert [a.get("timeout") for a in route.asked] == [30_000, 10_000]
    assert route.outcome == "abort:timedout"  # al terzo passo il tempo è finito


def test_follow_drops_credentials_when_the_site_changes() -> None:
    clock = [0.0]
    secret = {"accept": "*/*", "authorization": "Bearer finto", "cookie": "sessione=finta"}
    route = _Chain({"https://ditta-finta.it/script.js": "https://ditta-finta.it/a.js",
                    "https://ditta-finta.it/a.js": "https://cdn-finta.it/a.js"}, clock, headers=secret)
    webpolicy._follow(route, lambda url: True)
    assert route.outcome == "fulfill"
    same_site, other_site = route.asked[1]["headers"], route.asked[2]["headers"]
    assert same_site is None or "authorization" in same_site  # stesso sito: la richiesta resta com'è
    assert other_site == {"accept": "*/*"}


def test_redirect_to_a_never_read_site(site: _Site) -> None:
    site.chain = {URL: "https://it.indeed.com/offerte"}
    with pytest.raises(webpolicy.ForbiddenRedirect):
        _render()


def test_too_many_redirects(site: _Site) -> None:
    site.chain = {URL: URL + "?1", **{f"{URL}?{i}": f"{URL}?{i + 1}" for i in range(1, 10)}}
    assert "troppe volte" in _render().reason


def test_browser_errors_stay_on_the_page(site: _Site, monkeypatch: pytest.MonkeyPatch) -> None:
    def crash() -> str:
        raise PlaywrightError("Target page, context or browser has been closed")

    monkeypatch.setattr(_Page, "content", lambda self: crash())
    out = _render()
    assert out.reason == render.NOT_OPENED and site.log[-1] == "close"


def test_browser_that_does_not_start(site: _Site, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.core import browser

    def broken(p: Any) -> None:
        raise PlaywrightError("Executable doesn't exist at /ms-playwright/chromium")

    monkeypatch.setattr(browser, "launch_chromium", broken)
    with _robots("") as client, pytest.raises(render.RenderFailed) as exc:
        render.read_page(URL, None, "recipe_page", client=client)
    assert str(exc.value) == render.NO_BROWSER and "Executable" not in str(exc.value)


# --- revisione indipendente della PR #55 --------------------------------------------------------------------------

def test_compressed_json_size_is_the_decoded_one(site: _Site) -> None:
    """Con `Content-Encoding` il `content-length` è quello compresso: vale la dimensione decompressa della Resource
    Timing; senza (altro sito senza `Timing-Allow-Origin`), gzip e deflate con un rapporto realistico e il corpo
    controllato dopo la lettura; brotli, codifiche doppie e dimensione ignota no."""
    body = json.dumps({"jobs": JOBS}).encode()
    ats = json.dumps({"jobs": JOBS, "pad": "x" * 400_000}).encode()  # ~400 KB decompressi
    known = _Response("https://ditta-finta.it/api/nota", body, length=40, encoding="gzip")
    bomb = _Response("https://ditta-finta.it/api/bomba", body, length=40, encoding="gzip")
    other_site = _Response("https://ats-finto.io/api/offerte", ats, length=50_000, encoding="gzip")
    too_big = _Response("https://ats-finto.io/api/enorme", b" " * (render.RESPONSE_MAX + 1), length=60_000,
                        encoding="gzip")  # sembrava stare nel tetto: scartata dopo la lettura
    big_gzip = _Response("https://ats-finto.io/api/grande", body, length=200_000, encoding="gzip")
    unknown = _Response("https://ats-finto.io/api/ignota", body, length=None, encoding="gzip")
    unknown.request.size = 0
    brotli = _Response("https://ats-finto.io/api/br", body, length=40, encoding="br")
    twice = _Response("https://ats-finto.io/api/due", body, length=40, encoding="gzip, gzip")
    site.perf = [[known.url, len(body)], [bomb.url, 500_000_000]]
    site.responses = [known, bomb, other_site, too_big, big_gzip, unknown, brotli, twice]
    out = _render()
    assert [c.url for c in out.json_responses] == [known.url, other_site.url]
    assert too_big.read  # letta, poi scartata perché oltre il tetto
    assert not any(r.read for r in (bomb, big_gzip, unknown, brotli, twice))


def _hop(response: Any) -> _Route:
    route = _Route(_Request(URL, kind="document", navigation=True), {})
    route.fetch = lambda max_redirects=None, **_: response  # type: ignore[method-assign]
    webpolicy._one_hop(route, lambda target: None, lambda target: True)
    return route


class _Main(SimpleNamespace):
    def body(self) -> bytes:
        self.read = True
        return self.content


@pytest.mark.parametrize(("headers", "content", "outcome"), [
    ({"content-type": "text/html; charset=utf-8", "content-length": "20"}, b"<html></html>", "continue"),
    ({"content-type": "text/html", "content-length": "2000"}, b"x", "abort"),  # dichiarata oltre il tetto
    ({"content-type": "text/html", "content-encoding": "gzip"}, b"x" * 1500, "abort"),  # decompressa oltre il tetto
    ({"content-type": "text/html", "content-encoding": "gzip"}, b"<html></html>", "continue"),
    ({"content-type": "application/zip", "content-length": "20"}, b"PK", "abort"),  # non è una pagina
])
def test_main_page_size_and_type_checked_before_the_browser_gets_it(monkeypatch: pytest.MonkeyPatch,
                                                                    headers: dict[str, str], content: bytes,
                                                                    outcome: str) -> None:
    monkeypatch.setattr(webpolicy, "MAX_BYTES", 1000)
    main = _Main(status=200, headers=headers, content=content, read=False)
    assert _hop(main).outcome == outcome
    assert not (main.read and "content-length" in headers and "content-encoding" not in headers)


@pytest.mark.parametrize("where", ["state", "response", "embedded"])
def test_deeply_nested_json_does_not_stop_the_page(site: _Site, where: str) -> None:
    deep = "[" * 100_000 + "]" * 100_000
    if where == "state":
        site.state = {"__NUXT__": deep}
    elif where == "response":
        site.responses = [_Response("https://ditta-finta.it/api/profonda", deep.encode())]
    else:
        site.html = HTML.replace("</body>", f'<script id="__NEXT_DATA__" type="application/json">{deep}</script>'
                                            "</body>")
    assert render.jobs(_render(), URL, "recipe_page") == []


def test_page_time_cap_covers_redirects_and_the_wait(site: _Site, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(render.time, "monotonic", lambda: site.clock[0])
    site.goto_seconds = 20.0
    site.chain = {URL: URL + "?1", URL + "?1": URL + "?2", URL + "?2": URL + "?3"}
    out = _render()
    assert out.reason == render.TOO_SLOW
    assert site.timeouts[0] == render.GOTO_MS and site.timeouts[1] == (render.PAGE_SECONDS - 20) * 1000
    assert len(site.timeouts) == 3  # al terzo passo il tempo è finito: niente quarto goto


def _grow(page: _Page, kind: str) -> None:
    """Ogni passo carica cinque annunci in più con una richiesta della pagina."""
    page.site.links += 5
    page.site.height += 500
    page.site.html = page.site.html.replace("</body>", f"<p>passo {page.site.links}</p></body>")
    page.request("https://ditta-finta.it/api/altri")


def test_load_more_clicked_up_to_the_step_cap(site: _Site, monkeypatch: pytest.MonkeyPatch) -> None:
    waited: list[str] = []

    class _Rhythm(DomainRateLimiter):
        def wait(self, url: str) -> None:
            waited.append(url)

    monkeypatch.setattr(jsonld, "limiter", _Rhythm(0))
    site.button, site.on_step = "Carica altri annunci", _grow
    out = _render()
    assert site.log.count("click") == render.MORE_STEPS and "scroll" not in site.log
    assert f"<p>passo {3 + 5 * render.MORE_STEPS}</p>" in out.html  # la pagina dopo l'ultimo passo
    assert waited.count(URL) == 1 + render.MORE_STEPS  # ritmo per dominio a ogni passo
    assert ("https://ditta-finta.it/api/altri", "continue") in site.routed  # richieste dei passi dal filtro
    assert site.log[-1] == "close"


def test_infinite_scroll_stops_when_nothing_new_arrives(site: _Site) -> None:
    site.height = 3000  # più lunga della finestra

    def twice(page: _Page, kind: str) -> None:
        if page.site.log.count("scroll") <= 2:
            _grow(page, kind)

    site.on_step = twice
    out = _render()
    assert site.log.count("scroll") == 3 and "click" not in site.log
    assert "<p>passo 13</p>" in out.html


def test_button_that_loads_nothing_is_not_clicked_again(site: _Site) -> None:
    site.button = "Mostra altri"
    assert _render().reason == ""
    assert site.log.count("click") == 1


def test_short_page_without_button_has_no_steps(site: _Site) -> None:
    _render()
    assert "click" not in site.log and "scroll" not in site.log


@pytest.mark.parametrize("target", ["https://ditta-finta.it/privato/pagina-2", "https://ditta-finta.it/pagina-2"])
@pytest.mark.usefixtures("robots_on")
def test_load_more_that_leaves_the_page_keeps_what_was_read(site: _Site, target: str) -> None:
    """Un «carica altri» che apre un'altra pagina: robots.txt e filtro valgono anche lì, e si tiene la pagina letta
    prima del passo (niente errore della pagina intera)."""
    def leave(page: _Page, kind: str) -> None:
        outcome = page.request(target, navigation=True)
        if outcome != "abort":
            page.site.html = "<html><body>altra pagina</body></html>"
        page.site.keep = False

    site.button, site.on_step = "Carica altri", leave
    out = _render()
    assert out.reason == "" and out.html == HTML
    if "privato" in target:
        assert (target, "abort") in site.routed  # vietata da robots.txt: non scaricata


def test_steps_stop_at_the_page_deadline(site: _Site, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(render.time, "monotonic", lambda: site.clock[0])
    site.button, site.on_step = "Load more", _grow
    monkeypatch.setattr(render, "PAGE_SECONDS", 12.0)
    assert _render().reason == ""
    assert 0 < site.log.count("click") < render.MORE_STEPS and site.clock[0] <= 12.0


def test_load_more_never_sends_a_form_with_post(site: _Site) -> None:
    """Un passo che invia dati al sito (modulo in POST, anche dallo stesso sito) non parte: i passi chiedono solo."""
    def post(page: _Page, kind: str) -> None:
        if page.request("https://ditta-finta.it/altri", navigation=True, method="POST") != "abort":
            page.site.html = "<html><body>risposta al modulo</body></html>"
        page.site.keep = False

    site.button, site.on_step = "Carica altri", post
    out = _render()
    assert ("https://ditta-finta.it/altri", "abort") in site.routed and out.html == HTML


def test_load_more_post_search_from_the_page_still_passes(site: _Site) -> None:
    """Le richieste di dati in POST della pagina (ricerca Algolia o GraphQL) restano consentite: si leggono in sessione."""
    site.button = "Carica altri"
    site.on_step = lambda page, kind: page.request("https://ditta-finta.it/api/cerca", method="POST")
    _render()
    assert ("https://ditta-finta.it/api/cerca", "continue") in site.routed


def test_submit_button_of_a_post_form_is_not_clicked(site: _Site) -> None:
    site.button, site.post_submit = "Mostra altri", True
    assert _render().reason == ""
    assert "click" not in site.log
