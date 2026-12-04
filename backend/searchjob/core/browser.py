"""Avvio di Chromium per Playwright e apertura sicura delle pagine (PDF dei CV, form, lettura dei siti)."""

import os
from pathlib import Path
from typing import Any

BUNDLED = Path("/opt/pw-browsers/chromium")


def launch_chromium(playwright: Any) -> Any:
    exe = os.environ.get("PW_CHROMIUM") or (str(BUNDLED) if BUNDLED.exists() else None)
    return playwright.chromium.launch(executable_path=exe) if exe else playwright.chromium.launch()


def new_page(browser: Any) -> Any:
    """Unico modo di aprire una pagina: `page.route()` (`webpolicy.guard_requests`) non intercetta le richieste
    dei Service Worker, quindi si bloccano; il browser non scarica file (gli allegati passano da altre vie)."""
    return browser.new_page(service_workers="block", accept_downloads=False)
