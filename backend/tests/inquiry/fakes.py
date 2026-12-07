"""Finti condivisi dell'indagine (N1–N3): motori, siti, browser e orologio, senza rete né attese vere.

Uso tipico: `ctx = make_ctx()` e poi `ctx.search.results[...]`, `web.route(...)`; `make_ctx` restituisce anche
i finti per le asserzioni (`FakeWorld`)."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

from searchjob.inquiry.policy import BlockedSites, InquiryLimiter, host_of
from searchjob.inquiry.types import CollectContext, SourceStatus
from searchjob.jobs.websearch import DdgsBackend, WebResult

CLOUDFLARE = ("<html><head><title>Just a moment...</title></head><body>"
              "<script src='/cdn-cgi/challenge-platform/h/b/orchestrate/jsch/v1'></script></body></html>")
CAPTCHA_PAGE = ("<html><body><h1>Verifica</h1><iframe src='https://www.google.com/recaptcha/api2/anchor'></iframe>"
                "<p>Conferma di non essere un robot</p></body></html>")
LOGIN_WALL = ("<html><body><h1>Accedi per continuare</h1><form><input type='email' name='u'>"
              "<input type='password' name='p'></form></body></html>")


class FakeClock:
    """Orologio finto: `sleep` lo fa avanzare, nessuna attesa vera."""

    def __init__(self, now: float = 1000.0) -> None:
        self.now = now
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds

    def advance(self, seconds: float) -> None:
        self.now += seconds


Answer = list[WebResult] | Callable[[str], list[WebResult]]


class _Recorder:
    def __init__(self, results: dict[str, Answer] | None = None, error: str | None = None) -> None:
        self.results: dict[str, Answer] = dict(results or {})  # chiave: parola contenuta nella domanda; "*" = tutte
        self.error = error  # `last_error` dopo ogni domanda senza risultati (es. «troppe richieste»)
        self.queries: list[str] = []
        self.last_error: str | None = None

    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
        self.queries.append(query)
        for key, answer in self.results.items():
            if key == "*" or key.lower() in query.lower():
                found = answer(query) if callable(answer) else list(answer)
                self.last_error = None if found else self.error
                return found[:max_results]
        self.last_error = self.error
        return []


class FakeSearch(_Recorder):
    """Backend per azienda e agenzia (`SearchBackend`), come Tavily o Brave finti."""


class FakeDdgs(_Recorder, DdgsBackend):
    """Backend della persona: è un `DdgsBackend` (il tipo lo esige) che non va mai in rete."""


class FakeWeb:
    """Siti finti su `httpx.MockTransport`. `route(url_o_host, status, html, headers)`; senza rotta: 404."""

    def __init__(self) -> None:
        self.routes: dict[str, tuple[int, str, dict[str, str]]] = {}
        self.requests: list[str] = []

    def route(self, target: str, status: int = 200, html: str = "", headers: dict[str, str] | None = None) -> None:
        self.routes[target] = (status, html, dict(headers or {}))

    def answer(self, url: str) -> tuple[int, str, dict[str, str]]:
        return self.routes.get(url) or self.routes.get(host_of(url)) or self.routes.get("*") or (404, "", {})

    def _handle(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.requests.append(url)
        status, html, headers = self.answer(url)
        return httpx.Response(status, text=html, headers={"content-type": "text/html; charset=utf-8", **headers})

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self._handle), follow_redirects=False)

    def hosts(self) -> list[str]:
        return [host_of(u) for u in self.requests]


class FakePage:
    """Pagina Playwright finta: `goto` e `content` leggono da `FakeWeb`; registra ogni azione."""

    def __init__(self, web: FakeWeb, actions: list[str]) -> None:
        self.web, self.actions, self.url, self._html = web, actions, "", ""
        self.closed = False
        self.handlers: list[Callable[[Any], None]] = []

    @property
    def main_frame(self) -> FakePage:
        return self

    def on(self, event: str, handler: Callable[[Any], None]) -> None:  # solo ascolto: non tocca la pagina
        if event == "response":
            self.handlers.append(handler)

    def load(self, url: str, status: int, *, document: bool = True, frame: Any = None) -> Any:
        """Una risposta arriva al browser; `document` = nuovo caricamento (navigazione), non una risorsa."""
        request = type("Request", (), {"is_navigation_request": lambda _self: document})()
        response = type("Response", (), {"url": url.split("#")[0], "status": status, "headers": {},
                                         "request": request, "frame": frame or self})()
        for handler in self.handlers:
            handler(response)
        if document and frame is None:
            self.url = url
        return response

    def goto(self, url: str, **_: Any) -> Any:
        self.web.requests.append(url)
        self.actions.append("goto")
        status, self._html, headers = self.web.answer(url)
        response = self.load(url, status)
        response.headers = headers
        return response

    def content(self) -> str:
        return self._html

    def route(self, *_: Any, **__: Any) -> None:  # webpolicy.guard_requests
        self.actions.append("route")

    def route_web_socket(self, *_: Any, **__: Any) -> None:
        self.actions.append("route")

    @property
    def context(self) -> FakePage:  # `guard_requests` ferma anche le finestre aperte dalla pagina (contesto)
        return self

    def is_closed(self) -> bool:
        return self.closed

    def click(self, *_: Any, **__: Any) -> None:
        self.actions.append("click")

    def evaluate(self, *_: Any, **__: Any) -> None:
        self.actions.append("evaluate")

    def close(self) -> None:
        self.closed = True
        self.actions.append("close")


class FakeBrowser:
    """Browser finto: `new_context(**kwargs)` registra le opzioni (nessun `storage_state`, nessun profilo)."""

    def __init__(self, web: FakeWeb) -> None:
        self.web = web
        self.contexts: list[dict[str, Any]] = []
        self.actions: list[str] = []

    def new_context(self, **kwargs: Any) -> FakeBrowser:
        self.contexts.append(kwargs)
        return self

    def new_page(self) -> FakePage:
        return FakePage(self.web, self.actions)

    def close(self) -> None:
        self.actions.append("close")


@dataclass
class FakeWorld:
    clock: FakeClock
    search: FakeSearch
    person: FakeDdgs
    web: FakeWeb
    browser: FakeBrowser
    reports: list[str] = field(default_factory=list)
    statuses: list[SourceStatus] = field(default_factory=list)


def make_ctx(seconds: float = 180.0, **overrides: Any) -> tuple[CollectContext, FakeWorld]:
    """Contesto di raccolta tutto finto, con `seconds` alla scadenza sull'orologio finto."""
    clock = FakeClock()
    web = FakeWeb()
    world = FakeWorld(clock=clock, search=FakeSearch(), person=FakeDdgs(), web=web, browser=FakeBrowser(web))
    values: dict[str, Any] = {
        "search": world.search, "search_person": world.person, "client": web.client(),
        "browser": lambda: world.browser, "limiter": InquiryLimiter(clock=clock, sleep=clock.sleep),
        "blocked": BlockedSites(), "deadline": clock() + seconds, "report": world.reports.append,
        "on_status": world.statuses.append, "clock": clock,
    }
    values.update(overrides)
    return CollectContext(**values), world
