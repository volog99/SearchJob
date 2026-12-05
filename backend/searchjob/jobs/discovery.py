"""Scoperta di nuove fonti (spec Fase 10 §10.1): ricerca web → un solo classificatore (`classify_site`), senza AI.

Le fonti trovate restano «proposta» finché l'utente non le attiva; l'AI serve solo per imparare un sito, al clic.
LinkedIn, Indeed e simili non si leggono mai (solo avvisi email)."""

import uuid
from typing import Any

from sqlmodel import Session, col, select

from searchjob.ai.runner import auto_task
from searchjob.core import tasks
from searchjob.core.db import engine
from searchjob.jobs.esco import synonyms
from searchjob.jobs.models import Source
from searchjob.jobs.search import build_query
from searchjob.profiles import Preferences
from searchjob.profiles.models import Profile

MAX_QUERIES = 12


def discovery_queries(profile: Any, roles: list[str] | None = None, zone: str | None = None) -> list[str]:
    """Ricerche web per trovare siti di lavoro; mansioni e zona si possono cambiare prima di partire."""
    query = build_query(profile)
    prefs = Preferences.model_validate(profile.preferences or {})
    zone = (zone or query.zone or "Italia").strip()
    wanted = [r.strip() for r in (roles or query.roles) if r.strip()]
    roles = list(dict.fromkeys([*wanted[:3], *(s for r in wanted[:1] for s in synonyms(r)[:2])]))
    first = roles[0] if roles else "offerte lavoro"
    queries = [f"site:intervieweb.it {first} {zone}"]
    queries += [f'"lavora con noi" {s} {zone}' for s in prefs.sectors_wanted[:2]] or [f'"lavora con noi" {zone}']
    queries += [f"centro per l'impiego {zone} offerte di lavoro", f"agenzia per il lavoro {zone} offerte",
                f"site:myworkdayjobs.com Italia {first}"]
    for role in roles:
        queries += [f"site:intervieweb.it {role} {zone}", f"offerte lavoro {role} {zone}"]
    return list(dict.fromkeys(q.strip() for q in queries))[:MAX_QUERIES]


def run_discovery(session: Session, profile: Any, roles: list[str] | None = None,
                  zone: str | None = None) -> list[Source]:
    """Cerca e classifica i siti; restituisce le proposte aggiornate (una per dominio, mai doppioni)."""
    from searchjob.jobs.find_sources import (
        find_sites,  # import ritardato: find_sources usa questo modulo
    )

    result = find_sites(session, profile, roles=roles, zone=zone)
    domains = {s.domain for s in result.sites}
    return [s for s in session.exec(select(Source).where(Source.profile_id == profile.id,
                                                         Source.status == "proposta")).all()
            if s.config.get("domain") in domains]


def submit_discovery(session: Session, profile_id: uuid.UUID, roles: list[str] | None = None,
                     zone: str | None = None) -> tasks.Task:
    pending = session.exec(select(tasks.Task).where(tasks.Task.kind == "discovery.run",
                                                    col(tasks.Task.status).in_(("queued", "running")))).all()
    payload: dict[str, Any] = {"profile_id": str(profile_id)}
    if roles:
        payload["roles"] = roles
    if zone:
        payload["zone"] = zone
    return next((t for t in pending if t.payload.get("profile_id") == str(profile_id)), None) or tasks.submit(
        "discovery.run", payload)


@auto_task
def run_discovery_task(payload: dict[str, Any]) -> dict[str, Any]:
    from searchjob.jobs.find_sources import SearchUnavailable

    with Session(engine) as session:
        profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
        if profile is None:
            return {"saltata": "profilo eliminato"}
        try:
            found = run_discovery(session, profile, roles=payload.get("roles"), zone=payload.get("zone"))
        except SearchUnavailable as exc:
            raise RuntimeError(str(exc)) from None  # il motivo in chiaro nel pannello «Attività»
        return {"proposte": len(found)}


tasks.register("discovery.run", run_discovery_task, lane="discovery")
