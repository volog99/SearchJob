"""Avvio di Chromium per Playwright (PDF dei CV, compilazione dei form)."""

import os
from pathlib import Path
from typing import Any

BUNDLED = Path("/opt/pw-browsers/chromium")


def launch_chromium(playwright: Any) -> Any:
    exe = os.environ.get("PW_CHROMIUM") or (str(BUNDLED) if BUNDLED.exists() else None)
    return playwright.chromium.launch(executable_path=exe) if exe else playwright.chromium.launch()
