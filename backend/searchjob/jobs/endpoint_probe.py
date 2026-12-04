"""Endpoint pubblici usati dal sito stesso (spec Fonti intelligenti §2, metodo 2).

Si registrano le risposte JSON che la pagina carica (Playwright) e si tengono solo quelle con annunci,
senza login, senza token dell'utente e con al più una chiave pubblica di sola ricerca dichiarata dalla
pagina (es. Algolia). Mai chiavi segrete, mai login aggirati."""

import json
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from searchjob.jobs import webpolicy

_USER_AUTH = ("authorization", "cookie", "x-csrf-token", "x-xsrf-token")
_FORBIDDEN_NAME = re.compile(r"admin|secret|private|write|password|token", re.I)
_KEY_NAME = re.compile(r"(?:^|[-_])(?:api[-_]?key|key|apikey)$|application-id|app-id", re.I)
TITLE_KEYS = ("title", "titolo", "jobTitle", "job_title", "name", "position")


@dataclass
class Captured:
    url: str
    method: str
    status: int
    content_type: str
    request_headers: dict[str, str]
    body: str


@dataclass
class Endpoint:
    url: str
    method: str
    params: dict[str, str]
    key_kind: str  # nessuna | sola_ricerca
    headers: dict[str, str] = field(default_factory=dict)


def job_list(data: Any, depth: int = 0) -> list[dict[str, Any]]:
    """Prima lista di oggetti che sembrano annunci (hanno un titolo), cercata in profondità."""
    if depth > 4:
        return []
    if isinstance(data, list) and data and all(isinstance(i, dict) for i in data[:5]):
        if any(any(k in i for k in TITLE_KEYS) for i in data[:5]):
            return data
    children = data.values() if isinstance(data, dict) else data if isinstance(data, list) else []
    for child in children:
        if isinstance(child, (dict, list)) and (found := job_list(child, depth + 1)):
            return found
    return []


def _keys_ok(headers: dict[str, str], params: dict[str, str], page_html: str) -> tuple[bool, dict[str, str]]:
    """Solo chiavi con nome da sola ricerca e valore scritto nella pagina; restituisce gli header da riusare."""
    kept: dict[str, str] = {}
    for name, value in headers.items():
        low = name.lower()
        if low in _USER_AUTH or _FORBIDDEN_NAME.search(low):
            return False, {}
        if _KEY_NAME.search(low):
            if value not in page_html:
                return False, {}
            kept[low] = value
    for name, value in params.items():
        if _FORBIDDEN_NAME.search(name):
            return False, {}
        if _KEY_NAME.search(name) and value and value not in page_html:
            return False, {}
    return True, kept


def select_endpoints(captured: list[Captured], page_html: str) -> list[Endpoint]:
    found: list[Endpoint] = []
    for cap in captured:
        if cap.status != 200 or "json" not in cap.content_type.lower() or cap.method.upper() != "GET":
            continue
        if webpolicy.private(cap.url):
            continue
        params = dict(parse_qsl(urlsplit(cap.url).query, keep_blank_values=True))
        ok, headers = _keys_ok(cap.request_headers, params, page_html)
        if not ok:
            continue
        try:
            body = json.loads(cap.body)
        except ValueError:
            continue
        if not job_list(body):
            continue
        has_key = bool(headers) or any(_KEY_NAME.search(k) for k in params)
        found.append(Endpoint(url=cap.url, method="GET", params=params,
                              key_kind="sola_ricerca" if has_key else "nessuna", headers=headers))
    return found


def probe(url: str) -> list[Endpoint]:  # pragma: no cover - serve il browser; la logica è in select_endpoints
    from playwright.sync_api import sync_playwright

    from searchjob.core.browser import launch_chromium, new_page

    if webpolicy.never_read(url):
        raise PermissionError("Sito che SearchJob non legge")
    captured: list[Captured] = []

    def on_response(response: Any) -> None:
        if "json" in (response.headers.get("content-type") or ""):
            try:
                body = response.text()
            except Exception:  # noqa: BLE001 - corpo non leggibile: si salta
                return
            captured.append(Captured(response.url, response.request.method, response.status,
                                     response.headers.get("content-type", ""), dict(response.request.headers),
                                     body[:2_000_000]))

    with sync_playwright() as p:
        browser = launch_chromium(p)
        try:
            page = new_page(browser)
            webpolicy.guard_requests(page, url)  # redirect, iframe e script non escono verso la rete di casa
            page.on("response", on_response)
            page.goto(url, wait_until="networkidle", timeout=30_000)
            html = page.content()
        finally:
            browser.close()
    return select_endpoints(captured, html)
