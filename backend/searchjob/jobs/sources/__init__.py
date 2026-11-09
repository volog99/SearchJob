"""Registro degli adattatori delle fonti e normalizzazione dell'annuncio grezzo."""

import re
import uuid
from datetime import UTC, datetime

import httpx
from sqlmodel import Session, select

from searchjob.jobs.geo import find_comune
from searchjob.jobs.manual import parse_salary_it
from searchjob.jobs.models import JobPosting, Source
from searchjob.jobs.sources.base import RawJob, SearchQuery, SourceAdapter

__all__ = ["RawJob", "SearchQuery", "SourceAdapter", "ensure_default_sources", "fetch_source", "get_adapter", "normalize", "register_adapter"]

_ADAPTERS: dict[str, SourceAdapter] = {}


def register_adapter(adapter: SourceAdapter) -> None:
    _ADAPTERS[adapter.kind] = adapter


def get_adapter(kind: str) -> SourceAdapter:
    return _ADAPTERS[kind]


def _clean(text: str | None) -> str | None:
    if text is None:
        return None
    return re.sub(r"\s+", " ", text).strip() or None


def normalize(raw: RawJob) -> JobPosting:
    data = raw.model_dump(include=set(JobPosting.model_fields))
    for key in ("title", "company", "location", "contract", "schedule"):
        data[key] = _clean(data[key])
    if not data["comune"] and (comune := find_comune(data["location"])):
        data["comune"] = comune["n"]
    if data["salary_min"] is None and raw.salary_text:
        data["salary_min"], data["salary_max"], data["salary_unit"] = parse_salary_it(raw.salary_text)
    return JobPosting(**data)


DEFAULT_SOURCES = (("email_alert", "Avvisi email dei portali", "disattiva"),
                   ("manual", "Annunci aggiunti a mano", "attiva"),
                   ("adzuna", "Adzuna (serve una chiave gratuita)", "disattiva"),
                   ("jooble", "Jooble (serve una chiave gratuita)", "disattiva"))


def ensure_default_sources(session: Session, profile_id: uuid.UUID) -> list[Source]:
    """Crea le fonti predefinite alla prima lettura; restituisce tutte le fonti del profilo."""
    existing = list(session.exec(select(Source).where(Source.profile_id == profile_id)).all())
    kinds = {s.kind for s in existing}
    added = [Source(profile_id=profile_id, kind=k, name=n, status=st)
             for k, n, st in DEFAULT_SOURCES if k not in kinds]
    if added:
        session.add_all(added)
        session.commit()
        existing = list(session.exec(select(Source).where(Source.profile_id == profile_id)).all())
    return sorted(existing, key=lambda s: s.created_at)


def fetch_source(session: Session, source: Source, query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    """Esegue una fonte. Un errore la marca «errore» con il messaggio e non blocca le altre fonti;
    `last_run_at` avanza solo in caso di successo, così nessun annuncio va perso."""
    try:
        jobs = get_adapter(source.kind).fetch(source, query, client=client)
    except Exception as exc:  # noqa: BLE001 - qualunque guasto della fonte va mostrato all'utente
        source.status, source.last_error = "errore", (str(exc) or type(exc).__name__)[:500]
        jobs = []
    else:
        source.status = "attiva" if source.status == "errore" else source.status
        source.last_error, source.last_run_at = None, datetime.now(UTC)
    session.add(source)
    session.commit()
    return jobs


def _register_builtin() -> None:
    from searchjob.jobs.sources.adzuna import AdzunaAdapter
    from searchjob.jobs.sources.ats import AtsAdapter
    from searchjob.jobs.sources.email_alert import EmailAlertAdapter
    from searchjob.jobs.sources.jooble import JoobleAdapter
    from searchjob.jobs.sources.jsonld import JsonLdAdapter

    for adapter in (EmailAlertAdapter(), JsonLdAdapter(), AdzunaAdapter(), JoobleAdapter(), AtsAdapter()):
        register_adapter(adapter)


_register_builtin()
