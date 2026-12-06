"""Ricerca automatica: fonti → deduplica → link → esclusioni locali → punteggio a lotti → analisi approfondita."""

import logging
import threading
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import nulls_first
from sqlmodel import Session, col, select

from searchjob import monitor
from searchjob.ai.runner import AllModelsFailed, auto_task
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.core.errors import friendly
from searchjob.jobs import find_sources, webpolicy
from searchjob.jobs import limits as source_limits
from searchjob.jobs.contacts import save_contacts
from searchjob.jobs.dedup import KnownJobs, upsert_jobs
from searchjob.jobs.geo import distance_km
from searchjob.jobs.manual import USER_AGENT
from searchjob.jobs.models import (
    Job,
    JobMatch,
    JobPosting,
    SearchRun,
    Source,
    is_listing,
)
from searchjob.jobs.rules import hard_exclusions
from searchjob.jobs.score import deep_analyze, score_batch
from searchjob.jobs.sources import (
    SearchQuery,
    fetch_source,
    get_adapter,
    jsonld,
    missing_key,
)
from searchjob.jobs.sources.base import SourceDeferred
from searchjob.jobs.vote import min_score_for_vote
from searchjob.jobs.webpolicy import never_read
from searchjob.monitor import LinksEvent
from searchjob.notifications.service import notify
from searchjob.profiles import Preferences, Sheet
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

LOCK_MINUTES = 30
MAX_SCORED_PER_RUN = 100  # tetto di annunci valutati dall'AI per ricerca
RUNNABLE = ("attiva", "errore", "da_configurare", "in_attesa_chiave")  # si riprova alla ricerca dopo (senza chiave: nessuna rete)
LINK_CHECK_KINDS = {"email_alert"}  # gli avvisi possono essere vecchi; API e pagine sono appena lette
_locks: dict[uuid.UUID, threading.Lock] = {}
_locks_guard = threading.Lock()


def _offline(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("Rete delle fonti spenta (SOURCES_ONLINE=false: test o E2E)", request=request)


def sources_client() -> httpx.Client:
    """Client delle fonti per una ricerca. Con SOURCES_ONLINE spento (test, E2E) nessuna richiesta esce in rete:
    le fonti accese di serie (EURES, Jobicy…) finiscono in «errore» invece di chiamare i servizi veri."""
    transport = None if settings.SOURCES_ONLINE else httpx.MockTransport(_offline)
    return httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT}, transport=transport)



def _affinity_prefilter(session: Session, profile: Any, jobs: list[Job]) -> list[Job]:
    """Prefiltro locale (spec 2026-11-11 §5.2), spento di serie: gli annunci poco affini non vanno al Valutatore
    e restano visibili tra gli scartati con il motivo. Senza modello o con il profilo vuoto passano tutti."""
    app = get_settings(session)
    if not app.affinity_prefilter or not jobs:
        return jobs
    from searchjob.affinity.service import prefilter

    keep, low = prefilter(session, profile, jobs, app.affinity_threshold)
    for job, pct in low:
        session.merge(JobMatch(job_id=job.id, profile_id=profile.id,
                               excluded_reasons=[f"Poco affine al profilo (affinità locale {pct}%): non valutato dall'AI"]))
        job.status = "pronto"
        session.add(job)
    session.commit()
    return keep

def build_query(profile: Any) -> SearchQuery:
    """Ruoli e zona dalle preferenze, altrimenti dalla scheda; tutto vuoto → ricerca ampia."""
    prefs = Preferences.model_validate(profile.preferences or {})
    sheet = Sheet.model_validate(profile.sheet or {})
    roles = [r for r in prefs.roles_wanted if r.strip()]
    if not roles:
        candidates = [sheet.basics.label, *(w.position for w in sheet.work)]
        roles = list(dict.fromkeys(r.strip() for r in candidates if r and r.strip()))
    zone = prefs.zone or sheet.basics.location.city or None
    return SearchQuery(roles=roles[:5], zone=zone, radius_km=prefs.radius_km if prefs.zone else None)


def _should_check_link(url: str) -> bool:
    """Mai richieste automatiche ai portali che le vietano (LinkedIn, Indeed…) né a indirizzi privati."""
    return not never_read(url)


def link_dead(url: str, client: httpx.Client | None = None) -> bool:
    """Morto solo con 404/410: molti portali rispondono 403/999 ai programmi anche se l'annuncio è attivo."""
    owned = client is None
    client = client or httpx.Client(timeout=15, headers={"User-Agent": USER_AGENT})
    jsonld.limiter.wait(url)
    try:
        return webpolicy.safe_get(client, url).status_code in (404, 410)
    except (httpx.HTTPError, httpx.InvalidURL, PermissionError, ValueError):  # anche link malformati o troppo grandi
        return False
    finally:
        if owned:
            client.close()


def _running(session: Session, profile_id: uuid.UUID) -> SearchRun | None:
    since = datetime.now(UTC) - timedelta(minutes=LOCK_MINUTES)
    return session.exec(select(SearchRun).where(SearchRun.profile_id == profile_id, SearchRun.status == "in_corso",
                                                SearchRun.started_at >= since)).first()


def _too_far(posting: JobPosting, prefs: Preferences) -> str | None:
    if not (prefs.zone and prefs.radius_km and posting.comune):
        return None
    km = distance_km(posting.comune, prefs.zone)
    return f"Troppo lontano: {km:.0f} km" if km is not None and km > prefs.radius_km else None


def _ai_error(prefix: str, exc: AllModelsFailed) -> str:
    """Messaggio breve: il primo motivo e quanti altri tentativi sono falliti."""
    reasons = exc.reasons or [str(exc)]
    more = f" (e altri {len(reasons) - 1} tentativi)" if len(reasons) > 1 else ""
    return f"{prefix}: {reasons[0][:180]}{more}"[:300]


def _left_unscored(session: Session, profile_id: uuid.UUID, exclude: set[uuid.UUID]) -> list[Job]:
    """Annunci di ricerche precedenti rimasti senza punteggio (es. AI non raggiungibile): si riprovano."""
    pending = session.exec(select(Job).where(Job.profile_id == profile_id, Job.status == "in_analisi",
                                             Job.active == True)).all()  # noqa: E712
    return [j for j in pending if j.id not in exclude and session.get(JobMatch, j.id) is None]


def _recency(job: Job) -> datetime:
    return _aware(job.posted_at or job.created_at)


class _Stats:
    """Contatori locali: i commit intermedi fanno scadere l'oggetto SearchRun."""

    def __init__(self) -> None:
        self.collected = self.new = self.merged = self.excluded = self.scored = self.above_threshold = 0
        self.errors: list[str] = []
        self.notes: list[str] = []  # righe informative (es. fonti rinviate al giro dopo): non sono errori


def _pipeline(session: Session, profile: Any, run: _Stats) -> None:
    query = build_query(profile)
    prefs = Preferences.model_validate(profile.preferences or {})
    sheet = Sheet.model_validate(profile.sheet or {})
    oldest_first = nulls_first(col(Source.last_run_at).asc())  # oltre il tetto del modello locale tocca alle altre
    sources = session.exec(select(Source).where(Source.profile_id == profile.id,
                                                col(Source.status).in_(RUNNABLE)).order_by(oldest_first)).all()
    outdated = [s for s in session.exec(select(Source).where(Source.profile_id == profile.id,
                                                             Source.status == "da_aggiornare")
                                        .order_by(oldest_first)).all()
                if find_sources.fallback_allowed(session, s)]  # ripiego AI solo dopo la conferma del costo
    new_jobs: list[Job] = []
    known = KnownJobs()  # annunci del profilo letti una volta per tutta la ricerca (P9)
    checked = dead = 0  # link controllati e morti del giro: un solo evento nel monitor
    with sources_client() as client, source_limits.search_round(session) as local_round:  # tetto del modello locale
        total = len(sources) + len(outdated)
        for i, source in enumerate(sources):
            try:
                get_adapter(source.kind)
            except KeyError:
                continue  # es. "manual": annunci aggiunti a mano, niente da raccogliere
            if reason := missing_key(source.kind):  # senza chiave: saltata, con il motivo, non «errore»
                source.status, source.last_error = "in_attesa_chiave", reason
                session.add(source)
                session.commit()
                continue
            name = source.name or source.kind
            tasks.report(5 + 75 * i // max(1, total), f"Fonte {i + 1} di {total}: leggo {name}")
            raws = fetch_source(session, source, query, client)
            if source.status == "errore":
                run.errors.append(f"{source.name or source.kind}: {source.last_error}")
            run.collected += len(raws)
            new, merged = upsert_jobs(session, profile, raws, source_id=source.id, known=known)
            run.merged += merged
            fallback = {r.url for r in raws if r.raw.get("ripiego")}  # «oggetto + primo link»: link non affidabile
            for job in new:
                if (source.kind in LINK_CHECK_KINDS and job.url and job.url not in fallback
                        and _should_check_link(job.url)):
                    checked += 1
                    if link_dead(job.url, client):
                        dead += 1
                        job.active = False
                        session.add(job)
            new_jobs += new
        for j, source in enumerate(outdated, start=len(sources)):
            tasks.report(5 + 75 * j // max(1, total), f"Fonte {j + 1} di {total}: leggo {source.name} con l'AI")
            try:
                raws = find_sources.fallback_fetch(session, source, query, client)
            except SourceDeferred:
                source_limits.defer(source.name or source.kind)  # al giro dopo, senza errore: lo dice la nota
                continue
            except Exception as exc:  # noqa: BLE001 - il ripiego non deve fermare la ricerca
                run.errors.append(f"{source.name}: ripiego non riuscito: {friendly(exc)}")
                continue
            run.collected += len(raws)
            new, merged = upsert_jobs(session, profile, raws, source_id=source.id, known=known)
            run.merged += merged
            new_jobs += new
    if checked:
        monitor.emit(LinksEvent, checked=checked, dead=dead)
    if note := local_round.note():
        run.notes.append(note)
    for job in new_jobs:
        save_contacts(session, job)  # in locale, senza AI (spec Fonti intelligenti §7)
    run.new = len(new_jobs)
    to_score: list[Job] = []
    for job in (j for j in new_jobs if j.active):
        posting = JobPosting(**job.data)
        reasons = hard_exclusions(posting, prefs, sheet) + [r for r in [_too_far(posting, prefs)] if r]
        if reasons:
            session.merge(JobMatch(job_id=job.id, profile_id=profile.id, excluded_reasons=reasons))
            job.status = "pronto"
            session.add(job)
            run.excluded += 1
        else:
            to_score.append(job)
    session.commit()
    to_score += _left_unscored(session, profile.id, {j.id for j in new_jobs})
    to_score = sorted(to_score, key=_recency, reverse=True)[:MAX_SCORED_PER_RUN]  # gli altri alla prossima
    to_score = _affinity_prefilter(session, profile, to_score)
    tasks.report(80, f"Raccolti {run.collected} annunci ({run.new} nuovi): ne valuto {len(to_score)}")
    try:
        matches = score_batch(session, profile, to_score) if to_score else []
    except AllModelsFailed as exc:
        run.errors.append(_ai_error("Valutazione AI non riuscita", exc))
        matches = list(getattr(exc, "partial", []))  # i lotti già valutati hanno comunque l'analisi
    run.scored = len(matches)
    session.commit()  # i lotti già valutati restano anche se l'AI si è fermata a metà (regola 152)
    tasks.report(92, f"Valutati {run.scored} annunci: analizzo i migliori")
    app_settings = get_settings(session)
    threshold, notify_on = min_score_for_vote(app_settings.score_threshold), app_settings.notify_above_threshold
    for match in matches:
        if match.score >= threshold and not match.excluded_reasons:
            run.above_threshold += 1
            job = session.get(Job, match.job_id)
            if notify_on and job is not None:
                notify(session, profile.id, "sopra_soglia",
                       f"Nuovo annuncio adatto a te: {job.data.get('title') or 'annuncio'} ({match.score}/100)",
                       job.data.get("company"), link=f"/annunci?job={job.id}")
            try:
                deep_analyze(session, profile, job)  # type: ignore[arg-type]
            except AllModelsFailed as exc:
                run.errors.append(_ai_error("Analisi approfondita non riuscita", exc))


def run_search(session: Session, profile: Any) -> SearchRun:
    """Una sola ricerca per profilo alla volta: se un'altra è in corso (meno di 30 minuti) la restituisce."""
    with _locks_guard:
        lock = _locks.setdefault(profile.id, threading.Lock())
    if not lock.acquire(blocking=False):
        return _running(session, profile.id) or SearchRun(profile_id=profile.id, status="in_corso")
    try:
        if running := _running(session, profile.id):
            return running
        run = SearchRun(profile_id=profile.id)
        session.add(run)
        session.commit()
        stats = _Stats()
        try:
            _pipeline(session, profile, stats)
            status = "completata"
        except Exception as exc:  # noqa: BLE001 - il riepilogo deve sempre chiudersi
            session.rollback()
            stats.errors.append(f"Ricerca interrotta: {friendly(exc)}")
            status = "errore"
        for field in ("collected", "new", "merged", "excluded", "scored", "above_threshold", "errors", "notes"):
            setattr(run, field, getattr(stats, field))
        run.status, run.finished_at = status, datetime.now(UTC)
        session.add(run)
        session.commit()
        session.refresh(run)
        if stats.errors:
            notify(session, profile.id, "ricerca_errori", "Ricerca finita con errori", "; ".join(stats.errors[:3])[:500],
                   link="/annunci")
        return run
    finally:
        lock.release()


def last_run(session: Session, profile_id: uuid.UUID) -> SearchRun | None:
    """Ultima ricerca; una rimasta «in_corso» oltre il blocco (riavvio a metà) viene chiusa come interrotta."""
    run = session.exec(select(SearchRun).where(SearchRun.profile_id == profile_id)
                       .order_by(col(SearchRun.started_at).desc())).first()
    stale = datetime.now(UTC) - timedelta(minutes=LOCK_MINUTES)
    if (run and run.status == "in_corso" and _aware(run.started_at) < stale
            and not _running_search(session, profile_id)):  # una ricerca lunga ancora in corso non è interrotta
        run.status, run.finished_at = "errore", datetime.now(UTC)
        run.errors = [*run.errors, "Ricerca interrotta (SearchJob è stato chiuso o riavviato)"]
        session.add(run)
        session.commit()
        session.refresh(run)
    return run


def _running_search(session: Session, profile_id: uuid.UUID) -> bool:
    running = session.exec(select(tasks.Task).where(tasks.Task.kind == "search.run", tasks.Task.status == "running")).all()
    return any(t.payload.get("profile_id") == str(profile_id) for t in running)


def _pending_task(session: Session, kind: str, profile_id: uuid.UUID) -> tasks.Task | None:
    pending = session.exec(select(tasks.Task).where(tasks.Task.kind == kind,
                                                    col(tasks.Task.status).in_(("queued", "running")))).all()
    return next((t for t in pending if t.payload.get("profile_id") == str(profile_id)), None)


def submit_search(session: Session, profile_id: uuid.UUID) -> tasks.Task:
    return _pending_task(session, "search.run", profile_id) or tasks.submit("search.run",
                                                                           {"profile_id": str(profile_id)})


def _last_discovery(session: Session, profile_id: uuid.UUID) -> datetime | None:
    done = session.exec(select(tasks.Task).where(tasks.Task.kind == "discovery.run",
                                                 tasks.Task.status == "done")).all()  # una fallita non conta
    times = [t.created_at for t in done if t.payload.get("profile_id") == str(profile_id)]
    return max(times) if times else None


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def schedule_due() -> None:
    """Chiamata dal worker: ricerca ogni 24 ore, scoperta fonti ogni 30 giorni, senza doppioni in coda."""
    now = datetime.now(UTC)
    with Session(engine) as session:
        app = get_settings(session)
        search_every, discovery_every = timedelta(hours=app.search_every_hours), timedelta(days=app.discovery_every_days)
        for profile in session.exec(select(Profile)).all():
            last = last_run(session, profile.id)
            if (last is None or _aware(last.started_at) <= now - search_every) and not _pending_task(
                    session, "search.run", profile.id):
                tasks.submit("search.run", {"profile_id": str(profile.id), "auto": True})
            if (tasks.is_registered("discovery.run") and build_query(profile).roles
                    and not _pending_task(session, "discovery.run", profile.id)):
                found = _last_discovery(session, profile.id)
                if found is None or _aware(found) <= now - discovery_every:
                    tasks.submit("discovery.run", {"profile_id": str(profile.id), "auto": True})


@auto_task
def run_search_task(payload: dict) -> dict:
    with Session(engine) as session:
        profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
        if profile is None:
            return {"saltata": "profilo eliminato"}
        run = run_search(session, profile)
        from searchjob.actions.service import (
            expect_search,  # ricerca riuscita ma senza annunci: va segnalato
        )

        expect_search(session, user_id=profile.owner_id, profile_id=profile.id, collected=run.collected,
                      errors=list(run.errors or []))
        _save_labels(session, profile.id)
        if run.status == "completata" and settings.SCHEDULE_SEARCH:
            _precompute_commute(session, profile)
        return {"search_run_id": str(run.id), "status": run.status}


def _save_labels(session: Session, profile_id: uuid.UUID) -> None:
    """Etichette di età e di annuncio fantasma salvate a fine ricerca (le altre viste leggono il punteggio salvato):
    mai un errore per la ricerca, le riprova il job periodico."""
    from searchjob.jobs import freshness

    try:
        freshness.save_fresh_labels(session, profile_id)
    except Exception:  # noqa: BLE001 - le etichette sono un di più: la ricerca resta com'è
        session.rollback()
        logging.getLogger("searchjob").exception("Etichette degli annunci non salvate a fine ricerca")


def _precompute_commute(session: Session, profile: Any) -> None:
    """Tempi di viaggio in blocco per gli annunci nuovi (spec Tragitto reale §4): mai un errore per la ricerca."""
    from searchjob.commute.service import precompute

    try:
        jobs = session.exec(select(Job).where(Job.profile_id == profile.id, is_listing())).all()
        precompute(session, profile, [JobPosting.model_validate(j.data or {}) for j in jobs])
    except Exception:  # noqa: BLE001 - il tragitto è un di più: la ricerca resta riuscita
        session.rollback()


tasks.register("search.run", run_search_task)
if settings.SCHEDULE_SEARCH:
    tasks.register_periodic(schedule_due)
