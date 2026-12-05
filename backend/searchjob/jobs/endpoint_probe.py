"""Endpoint pubblici usati dal sito stesso (spec Fonti intelligenti §2, metodo 2).

Si registrano le risposte JSON che la pagina carica (Playwright) e si tengono solo quelle con annunci,
senza login, senza token dell'utente e con al più una chiave pubblica di sola ricerca dichiarata dalla
pagina (es. Algolia). Mai chiavi segrete, mai login aggirati. Le risposte di altri siti (banner dei cookie,
pubblicità) non danno annunci: solo lo stesso sito, un ATS noto o una ricerca con la chiave della pagina (errore 635)."""

import json
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from searchjob.jobs import webpolicy
from searchjob.jobs.json_jobs import FIELDS, first, job_list

_USER_AUTH = ("authorization", "cookie", "x-csrf-token", "x-xsrf-token")
_FORBIDDEN_NAME = re.compile(r"admin|secret|private|write|password|token", re.I)
_KEY_NAME = re.compile(r"(?:^|[-_])(?:api[-_]?key|key|apikey)$|application-id|app-id", re.I)
# domini registrabili degli ATS che una pagina carriere legge dal browser (come `sources/ats/detect.py`)
ATS_SITES = ("greenhouse.io", "lever.co", "smartrecruiters.com", "workable.com", "ashbyhq.com", "recruitee.com",
             "teamtailor.com", "personio.de", "personio.com", "breezy.hr", "bamboohr.com", "pinpointhq.com",
             "join.com", "myworkdayjobs.com", "intervieweb.it", "careers-page.com", "factorial.com", "factorialhr.com")
# secondi livelli dei domini nazionali (ditta.co.uk): il dominio registrabile ha tre etichette
_SECOND_LEVEL = {"co", "com", "net", "org", "gov", "edu", "ac", "or", "ne", "go", "gob", "nic"}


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


def site_key(url: str) -> str:
    """Dominio registrabile (www.ditta.it e api.ditta.it → ditta.it), senza l'elenco dei suffissi pubblici."""
    host = (urlsplit(url).hostname or "").lower().rstrip(".")
    labels = host.split(".")
    if len(labels) < 2 or host.replace(".", "").isdigit() or ":" in host:
        return host
    take = 3 if len(labels) > 2 and len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL else 2
    return ".".join(labels[-take:])


def same_site(url: str, page_url: str) -> bool:
    """La risposta viene dallo stesso sito della pagina (stesso dominio registrabile)."""
    return bool(page_url) and bool(site_key(page_url)) and site_key(url) == site_key(page_url)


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


def _job_origin(cap: Captured, page_url: str, headers: dict[str, str], page_html: str) -> bool:
    """Da dove si accettano annunci: stesso sito, un ATS noto o una ricerca con la chiave scritta nella pagina."""
    if same_site(cap.url, page_url) or site_key(cap.url) in ATS_SITES:
        return True
    params = parse_qsl(urlsplit(cap.url).query, keep_blank_values=True)
    return bool(headers) or any(_KEY_NAME.search(k) and v and v in page_html for k, v in params)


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


def select_endpoints(captured: list[Captured], page_html: str, page_url: str) -> list[Endpoint]:
    """Endpoint GET da rileggere ai giri dopo (le POST si leggono solo dentro il browser, spec js-formati §11)."""
    found: list[Endpoint] = []
    for cap in captured:
        ok, headers = _public(cap, page_html)
        if (not ok or cap.method.upper() != "GET" or not _job_origin(cap, page_url, headers, page_html)
                or not job_list(_body(cap))):
            continue
        params = dict(parse_qsl(urlsplit(cap.url).query, keep_blank_values=True))
        has_key = bool(headers) or any(_KEY_NAME.search(k) for k in params)
        found.append(Endpoint(url=cap.url, method="GET", params=params,
                              key_kind="sola_ricerca" if has_key else "nessuna", headers=headers))
    return found


def public_data(captured: list[Captured], page_html: str, page_url: str) -> list[Any]:
    """JSON delle risposte GET e POST che la pagina ha fatto da sé, con le stesse regole di `select_endpoints`."""
    out: list[Any] = []
    for cap in captured:
        ok, headers = _public(cap, page_html)
        if ok and _job_origin(cap, page_url, headers, page_html) and (data := _body(cap)) is not None:
            out.append(data)
    return out


def raw_jobs(items: list[dict[str, Any]], site: str, kind: str, company: str | None = None) -> list[Any]:
    """Annunci da oggetti JSON con i campi di `public_endpoint` (titolo obbligatorio, indirizzo relativo al sito)."""
    from datetime import UTC, datetime
    from urllib.parse import urljoin

    from searchjob.jobs.sources.base import RawJob

    jobs: list[RawJob] = []
    for item in items:
        fields = {name: first(item, keys) for name, keys in FIELDS.items()}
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
    return select_endpoints(rendered.json_responses, rendered.html, url)
