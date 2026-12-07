"""Avvio di Chromium per Playwright e apertura sicura delle pagine (PDF dei CV, form, lettura dei siti)."""

import contextlib
import os
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

BUNDLED = Path("/opt/pw-browsers/chromium")

_in_use = 0
_in_use_lock = threading.Lock()


@contextlib.contextmanager
def in_use_scope() -> Iterator[None]:
    """Conta un Chromium aperto finché si resta qui dentro (anche se l'avvio fallisce): lo legge il monitor."""
    global _in_use
    with _in_use_lock:
        _in_use += 1
    try:
        yield
    finally:
        with _in_use_lock:
            _in_use -= 1


def in_use() -> int:
    """Quanti Chromium sono aperti adesso da questo processo."""
    return _in_use


def launch_chromium(playwright: Any, *, headed: bool = False) -> Any:
    """`headed`: finestra visibile (l'utente accede da sé in «Impara un sito»)."""
    exe = os.environ.get("PW_CHROMIUM") or (str(BUNDLED) if BUNDLED.exists() else None)
    opts: dict[str, Any] = {"headless": False} if headed else {}
    return playwright.chromium.launch(executable_path=exe, **opts) if exe else playwright.chromium.launch(**opts)


def new_page(browser: Any) -> Any:
    """Unico modo di aprire una pagina: `page.route()` (`webpolicy.guard_requests`) non intercetta le richieste
    dei Service Worker, quindi si bloccano; il browser non scarica file (gli allegati passano da altre vie)."""
    return browser.new_page(service_workers="block", accept_downloads=False)
