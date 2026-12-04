"""Ogni pagina aperta dal browser automatico passa dal filtro delle richieste (analisi S6)."""

import contextlib
from typing import Any

import pytest

from searchjob.jobs import endpoint_probe, manual, render, webpolicy

URL = "https://ditta-finta.it/lavora-con-noi"


class _Page:
    def __init__(self, log: list[str]) -> None:
        self.log = log

    def goto(self, url: str, **kwargs: Any) -> None:
        self.log.append("goto")

    def set_default_timeout(self, ms: float) -> None:
        pass

    def set_extra_http_headers(self, headers: dict[str, str]) -> None:
        pass

    def wait_for_load_state(self, *args: Any, **kwargs: Any) -> None:
        pass

    def evaluate(self, *args: Any) -> dict[str, str]:
        return {}

    def content(self) -> str:
        return "<html></html>"

    def on(self, *args: Any) -> None:
        pass


class _Browser:
    def __init__(self, log: list[str]) -> None:
        self.log = log

    def new_page(self, **options: Any) -> _Page:
        self.log.append(f"page:{options.get('service_workers')}:{options.get('accept_downloads')}")  # pagina sicura (J0)
        return _Page(self.log)

    def close(self) -> None:
        pass


@pytest.fixture()
def log(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    import playwright.sync_api

    from searchjob.core import browser

    calls: list[str] = []
    monkeypatch.setattr(playwright.sync_api, "sync_playwright", lambda: contextlib.nullcontext(object()))
    monkeypatch.setattr(browser, "launch_chromium", lambda p: _Browser(calls))
    monkeypatch.setattr(webpolicy, "guard_requests", lambda page, url, **kw: calls.append(f"guard:{url}"))
    monkeypatch.setattr(webpolicy, "private", lambda url: False)
    monkeypatch.setattr(webpolicy, "never_read", lambda url, lim=None: False)
    monkeypatch.setattr(manual, "robots_for", lambda *a, **kw: _Allow())
    return calls


class _Allow:
    def can_fetch(self, *_: Any) -> bool:
        return True


def test_render_page_guards_before_navigation(log: list[str]) -> None:
    render.render_page(URL)
    assert log == ["page:block:False", f"guard:{URL}", "goto"]


def test_endpoint_probe_guards_before_navigation(log: list[str]) -> None:
    endpoint_probe.probe(URL)
    assert log == ["page:block:False", f"guard:{URL}", "goto"]
