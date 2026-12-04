"""Pagina sicura del browser (J0): Service Worker bloccati e download spenti, aperta solo da `core.browser`."""

import ast
from pathlib import Path
from typing import Any

from searchjob.core import browser

ROOT = Path(__file__).parents[2] / "searchjob"


class FakeBrowser:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def new_page(self, **options: Any) -> str:
        self.calls.append(options)
        return "pagina"


def test_new_page_blocks_service_workers_and_downloads() -> None:
    fake = FakeBrowser()
    assert browser.new_page(fake) == "pagina"
    # `route()` non vede le richieste dei Service Worker: senza blocco aggirerebbero `guard_requests`
    assert fake.calls == [{"service_workers": "block", "accept_downloads": False}]


def test_nobody_calls_new_page_directly() -> None:
    allowed = ROOT / "core" / "browser.py"
    offenders = []
    for path in ROOT.rglob("*.py"):
        if path == allowed:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "new_page"):
                offenders.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    assert offenders == [], f"usare core.browser.new_page(browser): {offenders}"

