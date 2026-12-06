"""Registro degli adattatori delle fonti e normalizzazione dell'annuncio grezzo."""

import logging
import re
import uuid
from datetime import UTC, datetime

import httpx
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from searchjob import monitor
from searchjob.core import keys
from searchjob.core.errors import friendly
from searchjob.jobs.geo import find_comune
from searchjob.jobs.manual import parse_salary_it, robots_seen
from searchjob.jobs.models import ROBOTS, JobPosting, Source
from searchjob.jobs.sources import discards
from searchjob.jobs.sources.base import (
    RawJob,
    SearchQuery,
    SourceAdapter,
    SourceDeferred,
    SourceNeedsSetup,
    SourcePaused,
)
from searchjob.monitor import SourceEvent

__all__ = ["RawJob", "SearchQuery", "SourceAdapter", "default_sources", "ensure_default_sources", "ensure_defaults_for_all",
           "fetch_source", "get_adapter", "missing_key", "normalize",
           "register_adapter"]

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
                   ("jooble", "Jooble (serve una chiave gratuita)", "disattiva"),
                   ("inpa", "Concorsi pubblici (inPA)", "disattiva"),
                   ("gu_concorsi", "Gazzetta Ufficiale · Concorsi", "disattiva"),
                   ("agency", "Agenzie per il lavoro (Randstad, Gi Group, Manpower, Adecco, Umana, Synergie)", "disattiva"),
                   # lavoro da remoto aperto all'Italia (T8): API pubbliche senza chiave, spente di serie
                   ("arbeitnow", "Arbeitnow (da remoto, Europa)", "disattiva"),
                   ("remotive", "Remotive (da remoto)", "disattiva"),
                   ("remoteok", "Remote OK (da remoto)", "disattiva"),
                   # centri per l'impiego italiani e UE (T10) e lavoro da remoto aperto all'Italia (T11): API e
                   # feed pubblici senza chiave, accesi di serie su richiesta dell'utente (03/12/2026). Nei test e
                   # negli E2E non escono in rete: SOURCES_ONLINE=false (search.sources_client)
                   ("eures", "EURES (centri per l'impiego italiani e UE)", "attiva"),
                   ("jobicy", "Jobicy (da remoto, Italia)", "attiva"),
                   ("himalayas", "Himalayas (da remoto, Italia)", "attiva"),
                   ("weworkremotely", "We Work Remotely (da remoto)", "attiva"),
                   ("hn_hiring", "Hacker News, «Who is hiring?» (da remoto o in Italia)", "attiva"))


def default_sources(profile_id: uuid.UUID, skip: set[str] | None = None) -> list[Source]:
    """Fonti predefinite da aggiungere al profilo (tranne i tipi in `skip`), non ancora salvate."""
    return [Source(profile_id=profile_id, kind=k, name=n, status=st)
            for k, n, st in DEFAULT_SOURCES if k not in (skip or set())]


def ensure_default_sources(session: Session, profile_id: uuid.UUID) -> list[Source]:
    """Aggiunge le fonti predefinite mancanti (all'avvio e prima di trovare o attivare una fonte; alla creazione del
    profilo nascono nello stesso commit); restituisce tutte le fonti del profilo.
    Con due richieste contemporanee l'indice unico blocca i doppioni e si riprova con quelle mancanti."""
    for _ in range(2):
        existing = list(session.exec(select(Source).where(Source.profile_id == profile_id)).all())
        added = default_sources(profile_id, {s.kind for s in existing})
        if not added:
            break
        session.add_all(added)
        try:
            session.commit()
            break
        except IntegrityError:  # un'altra richiesta ne ha appena create alcune
            session.rollback()
    existing = list(session.exec(select(Source).where(Source.profile_id == profile_id)).all())
    return sorted(existing, key=lambda s: s.created_at)


def ensure_defaults_for_all(session: Session) -> None:
    """All'avvio: fonti predefinite mancanti per ogni profilo (profili di versioni vecchie, fonti nuove, ripristino).
    Così l'elenco delle fonti (GET) legge soltanto (regole 68 e 110)."""
    from searchjob.profiles.models import Profile

    for profile_id in session.exec(select(Profile.id)).all():
        try:
            ensure_default_sources(session, profile_id)
        except Exception:  # noqa: BLE001 - un profilo che non riesce non ferma gli altri né l'avvio
            session.rollback()
            logging.getLogger("searchjob").exception("Fonti predefinite non aggiunte a un profilo")


# Fonti che senza la chiave API non possono leggere nulla: restano spente o vengono saltate, mai «errore».
KEY_SOURCES = {"adzuna": "Adzuna", "jooble": "Jooble"}


def missing_key(kind: str) -> str | None:
    """Motivo da mostrare se la fonte ha bisogno di una chiave che non c'è; `None` se può leggere."""
    name = KEY_SOURCES.get(kind)
    if name is None or keys.has_key(kind):
        return None
    return f"Serve la chiave {name}: inseriscila in Impostazioni → Chiavi API."


def fetch_source(session: Session, source: Source, query: SearchQuery, client: httpx.Client) -> list[RawJob]:
    """Esegue una fonte. Un errore la marca «errore» con il messaggio e non blocca le altre fonti;
    `last_run_at` avanza solo in caso di successo, così nessun annuncio va perso.
    Nel monitor: nome ripulito dallo schema, tipo, annunci ed esito; mai indirizzo, configurazione o messaggio."""
    with (monitor.track(SourceEvent, kind=source.kind, name=source.name or "") as row, discards.counting() as tally,
          robots_seen() as robots):
        try:
            jobs = get_adapter(source.kind).fetch(source, query, client=client)
        except SourcePaused as exc:
            source.status, source.last_error = "da_aggiornare", str(exc)[:500]
            jobs = []
            row.update(outcome="da_aggiornare")
        except SourceNeedsSetup as exc:
            source.status, source.last_error = "da_configurare", str(exc)[:500]
            jobs = []
            row.update(outcome="da_configurare")
        except SourceDeferred:
            jobs = []  # al giro dopo: stato, errore e data della visita restano come sono; lo dice la nota del giro
            row.update(outcome="rimandata")
            from searchjob.jobs import limits  # import ritardato: limits → settings

            limits.defer(source.name or source.kind)
        except Exception as exc:  # noqa: BLE001 - qualunque guasto della fonte va mostrato all'utente
            source.status, source.last_error = "errore", friendly(exc, ours=True)[:500]
            jobs = []
            row.update(outcome="errore", failure=monitor.failure_of(exc))
        else:
            source.status = ("attiva" if source.status in ("errore", "da_configurare", "in_attesa_chiave")
                             else source.status)
            source.last_error, source.last_run_at = None, datetime.now(UTC)
            source.config = discards.save(source.config or {}, tally)
            row.update(outcome="ok", jobs=len(jobs))
        if robots:
            source.config = {**(source.config or {}), ROBOTS: dict(robots)}
    session.add(source)
    session.commit()
    return jobs


_TENANT = {
    "greenhouse": r"[A-Za-z0-9_-]+", "lever": r"(eu:)?[A-Za-z0-9_-]+", "smartrecruiters": r"[A-Za-z0-9_-]+",
    "inrecruiting": r"[a-z0-9-]+", "workday": r"[a-z0-9-]+\.wd\d+/[A-Za-z0-9_-]+",
    "personio": r"[a-z0-9][a-z0-9-]*\.jobs\.personio\.(de|com)",
    # T11: l'azienda è un nome semplice, nel percorso o nel sottodominio della piattaforma
    **dict.fromkeys(("ashby", "workable"), r"[a-z0-9][a-z0-9._-]*"),
    "manatal": r"-?[a-z0-9][a-z0-9._-]*",  # esistono aziende col trattino iniziale (vedi `ats/detect`)
    **dict.fromkeys(("recruitee", "teamtailor", "breezy", "bamboohr", "pinpoint"), r"[a-z0-9][a-z0-9-]*"),
    # J4: bacheca di Factorial su uno dei suoi domini (elenco in `ats/detect.FACTORIAL_DOMAINS`), azienda su join.com
    "factorial": r"[a-z0-9][a-z0-9-]*\.factorial(?:hr)?\.(?:ae|be|ch|co|com|es|fr|it|ke|mx|pl|rs|ar|cl|co\.uk|"
                 r"com\.ar|com\.br|com\.de|de|pt)",
    "join": r"[A-Za-z0-9][A-Za-z0-9._-]*",
}


def validate_source_config(kind: str, config: dict) -> dict:
    """Config di una fonte aggiunta a mano: solo indirizzi http(s) pubblici e piattaforme riconosciute."""
    from searchjob.jobs import (
        webpolicy,  # import ritardato: webpolicy → dedup → questo modulo
    )
    from searchjob.jobs.sources.ats.detect import detect_ats

    config = dict(config)
    url = config.get("url")
    if url and (not str(url).startswith(("http://", "https://")) or webpolicy.private(url)):
        raise ValueError("Indirizzo non valido: serve una pagina web pubblica (http o https)")
    if kind == "jsonld" and not url:
        raise ValueError("Indica l'indirizzo della pagina degli annunci")
    if kind == "ats":
        if url:
            detected = detect_ats(url)
            if detected is None:
                raise ValueError("Piattaforma di selezione non riconosciuta per questo indirizzo")
            config["vendor"], config["tenant"] = detected
        vendor, tenant = config.get("vendor"), str(config.get("tenant") or "")
        if vendor not in _TENANT or not re.fullmatch(_TENANT[vendor], tenant):
            raise ValueError("Piattaforma o identificativo dell'azienda non validi")
    return config


def _register_builtin() -> None:
    from searchjob.jobs.sources.adzuna import AdzunaAdapter
    from searchjob.jobs.sources.agency_jsonld import AgencyAdapter
    from searchjob.jobs.sources.arbeitnow import ArbeitnowAdapter
    from searchjob.jobs.sources.ats import AtsAdapter
    from searchjob.jobs.sources.email_alert import EmailAlertAdapter
    from searchjob.jobs.sources.eures import EuresAdapter
    from searchjob.jobs.sources.gu_concorsi import GuConcorsiAdapter
    from searchjob.jobs.sources.himalayas import HimalayasAdapter
    from searchjob.jobs.sources.hn_hiring import HnHiringAdapter
    from searchjob.jobs.sources.inpa import InpaAdapter
    from searchjob.jobs.sources.jobicy import JobicyAdapter
    from searchjob.jobs.sources.jobspy import JobSpyAdapter
    from searchjob.jobs.sources.jooble import JoobleAdapter
    from searchjob.jobs.sources.jsonld import JsonLdAdapter
    from searchjob.jobs.sources.public_endpoint import PublicEndpointAdapter
    from searchjob.jobs.sources.recipe_page import RecipePageAdapter
    from searchjob.jobs.sources.remoteok import RemoteOkAdapter
    from searchjob.jobs.sources.remotive import RemotiveAdapter
    from searchjob.jobs.sources.weworkremotely import WeWorkRemotelyAdapter

    for adapter in (EmailAlertAdapter(), JsonLdAdapter(), AdzunaAdapter(), JoobleAdapter(), AtsAdapter(),
                    RecipePageAdapter(), PublicEndpointAdapter(), InpaAdapter(), GuConcorsiAdapter(),
                    AgencyAdapter(), JobSpyAdapter(), ArbeitnowAdapter(), RemotiveAdapter(), RemoteOkAdapter(),
                    EuresAdapter(), JobicyAdapter(), HimalayasAdapter(), WeWorkRemotelyAdapter(), HnHiringAdapter()):
        register_adapter(adapter)


_register_builtin()
