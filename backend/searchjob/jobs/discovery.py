"""Scoperta di nuove fonti: ricerca web → piattaforma ATS → JSON-LD/sitemap → Cacciatore (AI) solo se serve.
Le fonti trovate restano «proposta» finché l'utente non le attiva. LinkedIn, Indeed e simili non si leggono mai."""

import re
import uuid
from typing import Any

import httpx
from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.ai.runner import AllModelsFailed, run_role
from searchjob.core import tasks
from searchjob.core.db import engine
from searchjob.jobs import websearch
from searchjob.jobs.esco import synonyms
from searchjob.jobs.limits import limits
from searchjob.jobs.manual import USER_AGENT, fetch_page
from searchjob.jobs.models import Source
from searchjob.jobs.search import build_query
from searchjob.jobs.sources import jsonld
from searchjob.jobs.sources.ats.detect import detect_ats
from searchjob.jobs.sources.jsonld import extract_jobpostings, listing_urls
from searchjob.jobs.webpolicy import host as _host
from searchjob.jobs.webpolicy import never_read as _never_read
from searchjob.privacy.sanitize import sanitize_external
from searchjob.profiles.models import Profile
from searchjob.profiles.preferences import Preferences

MAX_QUERIES = 12
RESULTS_PER_QUERY = 8
MAX_CLASSIFIED = 30
MAX_AI_CALLS = 10
AI_TEXT = 6000
class ProposedSource(BaseModel):
    kind: str
    name: str
    config: dict[str, Any]


class _Budget:
    def __init__(self, ai: int = MAX_AI_CALLS) -> None:
        self.ai = ai


def discovery_queries(profile: Any) -> list[str]:
    query = build_query(profile)
    prefs = Preferences.model_validate(profile.preferences or {})
    zone = query.zone or "Italia"
    roles = list(dict.fromkeys([*query.roles[:3], *(s for r in query.roles[:1] for s in synonyms(r)[:2])]))
    first = roles[0] if roles else "offerte lavoro"
    queries = [f"site:intervieweb.it {first} {zone}"]
    queries += [f'"lavora con noi" {s} {zone}' for s in prefs.sectors_wanted[:2]] or [f'"lavora con noi" {zone}']
    queries += [f"centro per l'impiego {zone} offerte di lavoro", f"agenzia per il lavoro {zone} offerte",
                f"site:myworkdayjobs.com Italia {first}"]
    for role in roles:
        queries += [f"site:intervieweb.it {role} {zone}", f"offerte lavoro {role} {zone}"]
    return list(dict.fromkeys(q.strip() for q in queries))[:MAX_QUERIES]


def _ats(url: str) -> ProposedSource | None:
    found = detect_ats(url)
    if found is None:
        return None
    vendor, tenant = found
    return ProposedSource(kind="ats", name=f"{tenant.split('.')[0].split('/')[0]} ({vendor})",
                          config={"url": url, "vendor": vendor, "tenant": tenant})


def classify_url(url: str, client: httpx.Client, *, session: Session, profile: Any,
                 budget: _Budget | None = None) -> ProposedSource | None:
    lim = limits(session)
    if _never_read(url, lim):
        return None
    if found := _ats(url):
        return found
    jsonld.limiter.wait(url)
    try:
        html = fetch_page(url, client, respect_robots=lim.respect_robots, lim=lim)
    except (PermissionError, httpx.HTTPError, ValueError):
        return None  # robots.txt lo vieta o la pagina non risponde
    for href in re.findall(r'href=["\'](https?://[^"\']+)', html):
        if found := _ats(href):
            return found
    if extract_jobpostings(html, url) or _trial_extraction(url, client):
        return ProposedSource(kind="jsonld", name=_host(url), config={"url": url})
    budget = budget or _Budget()
    if budget.ai <= 0:
        return None
    budget.ai -= 1
    text, _ = sanitize_external(html)
    try:
        verdict = run_role("cacciatore", {"url": url, "testo": text[:AI_TEXT], "ruoli": build_query(profile).roles},
                           profile_id=profile.id, session=session)
    except AllModelsFailed:
        return None
    if not verdict.get("is_job_listing"):
        return None
    return ProposedSource(kind="jsonld", name=verdict.get("company") or _host(url),
                          config={"url": url, "non_strutturata": True,
                                  "nota": "Pagina con offerte ma senza dati strutturati: per ora non si legge in "
                                          f"automatico, controllala tu. {verdict.get('reason') or ''}".strip()})


def _trial_extraction(url: str, client: httpx.Client, samples: int = 2) -> bool:
    """Prova di estrazione (spec §7.2): almeno una pagina della sitemap deve contenere un JobPosting."""
    for page in listing_urls(url, client)[:samples]:
        jsonld.limiter.wait(page)
        try:
            if extract_jobpostings(fetch_page(page, client), page):
                return True
        except (PermissionError, httpx.HTTPError, ValueError):
            continue
    return False


def _identity(kind: str, config: dict[str, Any]) -> str:
    if kind == "ats":
        found = (config.get("vendor"), config.get("tenant")) if config.get("tenant") else detect_ats(config.get("url"))
        return f"ats:{found[0]}:{found[1]}" if found else f"ats:{config.get('url')}"
    return f"{kind}:{_host(config.get('url') or '')}"


def run_discovery(session: Session, profile: Any, client: httpx.Client | None = None) -> list[Source]:
    backend = websearch.get_backend()
    existing = {_identity(s.kind, s.config)
                for s in session.exec(select(Source).where(Source.profile_id == profile.id)).all()}
    owned = client is None
    client = client or httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT})
    try:
        return _discover(session, profile, client, backend, existing)
    finally:
        if owned:
            client.close()


def _discover(session: Session, profile: Any, client: httpx.Client, backend: Any, existing: set[str]) -> list[Source]:
    budget, checked, created = _Budget(), 0, []
    seen_hosts: set[str] = set()
    queries = list(discovery_queries(profile))
    for n, query in enumerate(queries):
        session.commit()  # niente scritture aperte mentre l'avanzamento scrive (SQLite)
        tasks.report(5 + 90 * n // max(1, len(queries)),
                     f"Ricerca {n + 1} di {len(queries)}: {checked} siti controllati, {len(created)} proposte")
        for result in backend.search(query, max_results=RESULTS_PER_QUERY):
            host = _host(result.url)
            if checked >= MAX_CLASSIFIED or (host in seen_hosts and not detect_ats(result.url)):
                continue
            seen_hosts.add(host)
            checked += 1
            proposal = classify_url(result.url, client, session=session, profile=profile, budget=budget)
            if proposal is None or (key := _identity(proposal.kind, proposal.config)) in existing:
                continue
            existing.add(key)
            source = Source(profile_id=profile.id, kind=proposal.kind, name=proposal.name,
                            config=proposal.config, status="proposta")
            session.add(source)
            created.append(source)
    session.commit()
    for source in created:
        session.refresh(source)
    return created


def submit_discovery(session: Session, profile_id: uuid.UUID) -> tasks.Task:
    pending = session.exec(select(tasks.Task).where(tasks.Task.kind == "discovery.run",
                                                    col(tasks.Task.status).in_(("queued", "running")))).all()
    return next((t for t in pending if t.payload.get("profile_id") == str(profile_id)), None) or tasks.submit(
        "discovery.run", {"profile_id": str(profile_id)})


def run_discovery_task(payload: dict) -> dict:
    with Session(engine) as session:
        profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
        if profile is None:
            return {"saltata": "profilo eliminato"}
        return {"proposte": len(run_discovery(session, profile))}


tasks.register("discovery.run", run_discovery_task, lane="discovery")
