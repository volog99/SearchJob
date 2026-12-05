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


def _public(cap: Captured, page_html: str) -> tuple[bool, dict[str, str]]:
    """Risposta JSON riuscita, su Internet, senza credenziali dell'utente e con al più chiavi di sola ricerca scritte
    nella pagina; restituisce gli header da riusare."""
    if cap.status != 200 or "json" not in cap.content_type.lower() or webpolicy.private(cap.url):
        return False, {}
    params = dict(parse_qsl(urlsplit(cap.url).query, keep_blank_values=True))
    return _keys_ok(cap.request_headers, params, page_html)


def is_public(cap: Captured, page_html: str) -> bool:
    """La risposta passa le regole di `public_data` (niente credenziali dell'utente, solo chiavi di sola ricerca)."""
    return _public(cap, page_html)[0]


def _body(cap: Captured) -> Any:
    try:
        return json.loads(cap.body)
    except (ValueError, RecursionError):
        return None


def select_endpoints(captured: list[Captured], page_html: str) -> list[Endpoint]:
    """Endpoint GET da rileggere ai giri dopo (le POST si leggono solo dentro il browser, spec js-formati §11)."""
    found: list[Endpoint] = []
    for cap in captured:
        ok, headers = _public(cap, page_html)
        if not ok or cap.method.upper() != "GET" or not job_list(_body(cap)):
            continue
        params = dict(parse_qsl(urlsplit(cap.url).query, keep_blank_values=True))
        has_key = bool(headers) or any(_KEY_NAME.search(k) for k in params)
        found.append(Endpoint(url=cap.url, method="GET", params=params,
                              key_kind="sola_ricerca" if has_key else "nessuna", headers=headers))
    return found


def public_data(captured: list[Captured], page_html: str) -> list[Any]:
    """JSON delle risposte GET e POST che la pagina ha fatto da sé, con le stesse regole di `select_endpoints`."""
    return [data for cap in captured if _public(cap, page_html)[0] and (data := _body(cap)) is not None]


def raw_jobs(items: list[dict[str, Any]], site: str, kind: str, company: str | None = None) -> list[Any]:
    """Annunci da oggetti JSON con i campi di `public_endpoint` (titolo obbligatorio, indirizzo relativo al sito)."""
    from datetime import UTC, datetime
    from urllib.parse import urljoin

    from searchjob.jobs.sources.base import RawJob
    from searchjob.jobs.sources.public_endpoint import (  # import ritardato: public_endpoint importa questo modulo
        _FIELDS,
        _first,
    )

    jobs: list[RawJob] = []
    for item in items:
        fields = {name: _first(item, keys) for name, keys in _FIELDS.items()}
        if not fields["title"]:
            continue
        url = urljoin(site, fields.pop("url")) if fields.get("url") else None
        jobs.append(RawJob(source_kind=kind, fetched_at=datetime.now(UTC), url=url, title=fields["title"],
                           company=fields["company"] or company, location=fields["location"],
                           posted_at=fields["posted_at"], description=fields["description"], read_with="json"))
    return jobs


def probe(url: str) -> list[Endpoint]:
    """Endpoint pubblici della pagina, dalle risposte che il browser ha letto durante la resa (`render.render_page`)."""
    from searchjob.jobs.render import (
        render_page,  # import ritardato: render importa questo modulo
    )

    rendered = render_page(url)
    return select_endpoints(rendered.json_responses, rendered.html)
