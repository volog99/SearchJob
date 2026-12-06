# Adattato da JobSpy/jobspy/indeed/__init__.py e JobSpy/jobspy/indeed/constant.py (licenza MIT)
"""Indeed Italia tramite l'API GraphQL dell'app (come JobSpy). Indeed vieta la lettura automatica nei termini
d'uso: la fonte resta «da configurare» finché la «Lista dei portali che vietano la lettura» è accesa, e si
aggiunge solo con la conferma registrata nell'audit (catalog/connector_setup). La chiave dell'app non sta nel
codice: la inserisce l'amministratore nella scheda del connettore JobSpy e resta nella cassaforte."""

import json
from datetime import UTC, date, datetime
from typing import Any

import httpx
from sqlalchemy.orm import object_session
from sqlmodel import Session

from searchjob.core import keys
from searchjob.core.errors import friendly
from searchjob.jobs.limits import Limits, limits
from searchjob.jobs.models import EXCEPTION, Source
from searchjob.jobs.sources.base import (
    RawJob,
    SearchQuery,
    SourceNeedsSetup,
    html_text,
    search_terms,
)
from searchjob.jobs.sources.jsonld import DomainRateLimiter

API_URL = "https://apis.indeed.com/graphql"
BASE_URL = "https://it.indeed.com"
PER_PAGE = 25
MAX_TERMS = 3
DEFAULT_RADIUS_MILES = 25
KEEP_SEEN = 500
KEY_SECRET = keys.library_secret_name("indeed")  # lo stesso nome di `cassaforte` nella voce jobspy di catalog/connectors.yaml
MISSING_KEY = "Manca la chiave per Indeed: inseriscila nelle impostazioni del connettore JobSpy"
LOCKED = "La cassaforte è bloccata: sbloccala per leggere la chiave di Indeed"
HEADERS = {
    "content-type": "application/json",
    "accept": "application/json",
    "accept-language": "it-IT,it;q=0.9",
    "user-agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
                  "Mobile/15E148 Indeed App 193.1",
    "indeed-app-info": "appv=193.1; appid=com.indeed.jobsearch; osv=16.6.1; os=ios; dtype=phone",
    "indeed-co": "IT",
    "indeed-locale": "it-IT",
}
QUERY = """
query GetJobData {{
  jobSearch({what} {location} limit: {limit} sort: DATE) {{
    results {{
      job {{
        key title sourceEmployerName dateOnIndeed
        description {{ html }}
        location {{ countryCode admin1Code city }}
        employer {{ name }}
      }}
    }}
  }}
}}"""
limiter = DomainRateLimiter(interval=2.0)  # al massimo una richiesta ogni 2 secondi verso Indeed
BLOCKED = ("Indeed è nella «Lista dei portali che vietano la lettura»: finché la lista è accesa la fonte non legge "
           "nulla. Per usarla spegni la lista in Annunci › Limiti, accettando il rischio di blocco")


def current_limits(source: Source) -> Limits:
    """Limiti dalla sessione che sta leggendo la fonte (o una nuova, se la fonte non ne ha)."""
    session = object_session(source)
    if session is not None:
        return limits(session)  # type: ignore[arg-type]
    from searchjob.core.db import engine

    with Session(engine) as fresh:
        return limits(fresh)


def _api_key() -> str | None:
    from searchjob.core.vault import VaultLocked, vault

    try:
        return vault.get_secret(KEY_SECRET)
    except VaultLocked:
        raise RuntimeError(LOCKED) from None


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _posted(value: Any) -> str | None:
    """Data di pubblicazione: millisecondi (numero o testo) oppure data ISO; il resto si ignora."""
    try:
        if isinstance(value, str) and value.strip().isdigit():
            value = int(value.strip())
        if isinstance(value, int | float) and not isinstance(value, bool):
            return datetime.fromtimestamp(value / 1000, UTC).date().isoformat()
        if isinstance(value, str):
            return date.fromisoformat(value.strip()[:10]).isoformat()
    except (ValueError, OverflowError, OSError):
        return None
    return None


def _query(term: str, query: SearchQuery) -> str:
    what = f"what: {json.dumps(term, ensure_ascii=False)}" if term.strip() else ""
    radius = round(query.radius_km / 1.609) if query.radius_km else DEFAULT_RADIUS_MILES
    where = (f"location: {{where: {json.dumps(query.zone, ensure_ascii=False)}, radius: {radius}, radiusUnit: MILES}}"
             if query.zone else "")
    return QUERY.format(what=what, location=where, limit=PER_PAGE)


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _job(item: dict[str, Any], now: datetime) -> RawJob | None:
    key = item.get("key")
    if not key or not isinstance(key, str | int):
        return None
    place, employer = _dict(item.get("location")), _dict(item.get("employer"))
    company = _text(employer.get("name")) or _text(item.get("sourceEmployerName"))
    where = ", ".join(p for p in (_text(place.get("city")), _text(place.get("admin1Code"))) if p) or None
    return RawJob(source_kind="jobspy", fetched_at=now, external_id=f"indeed:{key}",
                  title=html_text(_text(item.get("title"))), company=company, location=where,
                  url=f"{BASE_URL}/viewjob?jk={key}",
                  description=html_text(_text(_dict(item.get("description")).get("html"))),
                  posted_at=_posted(item.get("dateOnIndeed")), raw={"board": "indeed"})


def _results(client: httpx.Client, body: dict[str, Any], key: str) -> list[Any]:
    limiter.wait(API_URL)
    try:
        response = client.post(API_URL, json=body, headers={**HEADERS, "indeed-api-key": key}, timeout=30)
        response.raise_for_status()
        search = _dict(_dict(response.json()).get("data")).get("jobSearch")
    except httpx.HTTPError as exc:
        raise RuntimeError(f"Indeed non risponde: {friendly(exc)}") from None
    except (ValueError, TypeError):
        raise RuntimeError("Indeed ha risposto in un formato illeggibile") from None
    if not isinstance(search, dict):
        raise RuntimeError("Indeed ha cambiato il formato della risposta")
    results = search.get("results")
    return results if isinstance(results, list) else []


class JobSpyAdapter:
    kind = "jobspy"

    def fetch(self, source: Source, query: SearchQuery, *, client: httpx.Client) -> list[RawJob]:
        if current_limits(source).blocked_list and EXCEPTION not in (source.config or {}):
            raise SourceNeedsSetup(BLOCKED)
        key = _api_key()
        if not key:
            raise RuntimeError(MISSING_KEY)
        now = datetime.now(UTC)
        seen = [str(s) for s in (source.config or {}).get("visti") or []]
        known = set(seen)
        jobs: list[RawJob] = []
        for term in search_terms(query, MAX_TERMS):
            for result in _results(client, {"query": _query(term, query)}, key):
                job = _job(_dict(_dict(result).get("job")), now)
                job_key = job.external_id.removeprefix("indeed:") if job and job.external_id else None
                if job is None or job_key is None or job_key in known:
                    continue  # già letto in questa ricerca o in una precedente
                jobs.append(job)
                seen.append(job_key)
                known.add(job_key)
        source.config = {**(source.config or {}), "visti": seen[-KEEP_SEEN:]}
        return jobs
