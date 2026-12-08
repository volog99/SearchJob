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
from searchjob.jobs import find_sources, source_failures, webpolicy
from searchjob.jobs import limits as source_limits
from searchjob.jobs.contacts import save_contacts_batch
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
from searchjob.jobs.saved_search import SavedSearch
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
_stops: set[uuid.UUID] = set()  # profili con un «Ferma la ricerca» in attesa (F15): vale per il giro in corso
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


def _jobs_word(n: int) -> str:
    return f"{n} annuncio" if n == 1 else f"{n} annunci"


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
        self.events: list[dict[str, Any]] = []  # F16: un evento per fonte, in ordine
        self.run_id: uuid.UUID | None = None


def request_stop(profile_id: uuid.UUID) -> None:
    """«Ferma la ricerca»: il giro in corso smette alla prossima fonte; ciò che è già raccolto e valutato resta."""
    _stops.add(profile_id)


def _stopped(profile_id: uuid.UUID) -> bool:
    return profile_id in _stops


def with_filters(query: SearchQuery, filters: dict[str, Any]) -> SearchQuery:
    """La ricerca salvata cambia solo ciò che dice: mansioni, luogo, raggio e giorni; il resto resta delle Preferenze."""
    roles = [r.strip() for r in str(filters.get("ruoli") or "").replace(";", ",").split(",") if r.strip()]
    zone = str(filters.get("luogo") or "").strip() or None
    radius, days = filters.get("raggio"), filters.get("giorni")
    update: dict[str, Any] = {}
    if roles:
        update["roles"] = roles[:5]
    if zone:
        update["zone"], update["radius_km"] = zone, None  # un luogo nuovo non eredita il raggio di un altro
    if isinstance(radius, (int, float)) and not isinstance(radius, bool) and radius > 0:
        update["radius_km"] = int(radius)
    if isinstance(days, (int, float)) and not isinstance(days, bool) and days > 0:
        update["max_days_old"] = int(days)
    return query.model_copy(update=update)


def _event(stats: _Stats, source: str, state: str, count: int | None = None, message: str | None = None) -> None:
    """Evento di una fonte: in lista e subito nel database, così l'avanzamento in diretta lo legge (F16)."""
    stats.events.append({"seq": len(stats.events) + 1, "source": source[:80], "state": state, "count": count,
                         "message": (message or "")[:200] or None, "at": datetime.now(UTC).isoformat()})
    if stats.run_id is None:
        return
    try:
        with Session(engine) as other:  # sessione breve: quella della ricerca non si tocca (regola 10)
            row = other.get(SearchRun, stats.run_id)
            if row is not None:
                row.events = list(stats.events)
                other.add(row)
                other.commit()
    except Exception:  # noqa: BLE001 - l'avanzamento in diretta non deve fermare la ricerca
        logging.getLogger("searchjob").exception("Eventi della ricerca non salvati")


def _pipeline(session: Session, profile: Any, run: _Stats, query: SearchQuery | None = None) -> None:
    query = query or build_query(profile)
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
            if _stopped(profile.id):
                break
            try:
                get_adapter(source.kind)
            except KeyError:
                continue  # es. "manual": annunci aggiunti a mano, niente da raccogliere
            name = source.name or source.kind
            if reason := missing_key(source.kind):  # senza chiave: saltata, con il motivo, non «errore»
                source.status, source.last_error = "in_attesa_chiave", reason
                session.add(source)
                session.commit()
                _event(run, name, "da_configurare", message=reason)
                continue
            if source.status == "errore":
                _event(run, name, "nuovo_tentativo", message="Riprovo: l'ultima volta non aveva risposto")
            tasks.report(5 + 75 * i // max(1, total), f"Fonte {i + 1} di {total}: leggo {name}")
            raws = fetch_source(session, source, query, client)
            failed = source.status == "errore"
            source_failures.record(session, profile.id, source)
            if failed:
                run.errors.append(f"{source.name or source.kind}: {source.last_error}")
                _event(run, name, "errore", message=source.last_error)
            elif source.status in ("da_configurare", "da_aggiornare"):
                _event(run, name, source.status, message=source.last_error)
            else:
                _event(run, name, "risposta", count=len(raws))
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
            if _stopped(profile.id):
                break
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
    # in locale, senza AI (spec Fonti intelligenti §7); un SAVEPOINT per annuncio e un solo commit (pulizia 5a)
    saved = save_contacts_batch(session, new_jobs)
    if saved.failed:
        run.errors.append(f"Contatti non salvati per {_jobs_word(saved.failed)}")
    if saved.book_failed:
        run.errors.append(f"Rubrica non aggiornata per {_jobs_word(saved.book_failed)}: "
                          "i contatti restano nella scheda dell'annuncio")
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
    if _stopped(profile.id):  # fermata: gli annunci raccolti restano, senza voto, per la prossima ricerca
        run.notes.append(f"Ricerca fermata da te: tenuti i {run.collected} annunci raccolti; "
                         "quelli senza voto lo riceveranno alla prossima ricerca")
        _event(run, "Ricerca", "fermata", count=run.collected)
        return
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
            hit = session.get(Job, match.job_id)
            if hit is None:
                continue  # annuncio tolto nel frattempo
            if notify_on:
                notify(session, profile.id, "sopra_soglia",
                       f"Nuovo annuncio adatto a te: {hit.data.get('title') or 'annuncio'} ({match.score}/100)",
                       hit.data.get("company"), link=f"/annunci?job={hit.id}")
            if _stopped(profile.id):
                break  # fermata: i voti già dati restano, l'analisi approfondita si salta
            try:
                deep_analyze(session, profile, hit)
            except AllModelsFailed as exc:
                run.errors.append(_ai_error("Analisi approfondita non riuscita", exc))


def run_search(session: Session, profile: Any, saved: SavedSearch | None = None) -> SearchRun:
    """Una sola ricerca per profilo alla volta: se un'altra è in corso (meno di 30 minuti) la restituisce.
    Con una ricerca salvata (F12) mansioni, luogo, raggio e giorni sono i suoi; a fine giro ricorda l'ultima volta."""
    with _locks_guard:
        lock = _locks.setdefault(profile.id, threading.Lock())
    if not lock.acquire(blocking=False):
        return _running(session, profile.id) or SearchRun(profile_id=profile.id, status="in_corso")
    try:
        if running := _running(session, profile.id):
            return running
        _stops.discard(profile.id)  # un «Ferma» rimasto da un giro già finito non ferma questo
        run = SearchRun(profile_id=profile.id, saved_search_id=saved.id if saved else None)
        session.add(run)
        session.commit()
        stats = _Stats()
        stats.run_id = run.id
        saved_id, saved_name, saved_alert = (saved.id, saved.name, saved.alert) if saved else (None, "", False)
        query = with_filters(build_query(profile), saved.filters or {}) if saved else None
        try:
            _pipeline(session, profile, stats, query) if query else _pipeline(session, profile, stats)
            status = "completata"
        except Exception as exc:  # noqa: BLE001 - il riepilogo deve sempre chiudersi
            session.rollback()
            stats.errors.append(f"Ricerca interrotta: {friendly(exc)}")
            status = "errore"
        for field in ("collected", "new", "merged", "excluded", "scored", "above_threshold", "errors", "notes",
                      "events"):
            setattr(run, field, getattr(stats, field))
        run.status, run.finished_at = status, datetime.now(UTC)
        session.add(run)
        session.commit()
        session.refresh(run)
        if saved_id is not None:
            _saved_done(session, profile.id, saved_id, saved_name, saved_alert, run)
        if stats.errors:
            notify(session, profile.id, "ricerca_errori", "Ricerca finita con errori", "; ".join(stats.errors[:3])[:500],
                   link="/annunci")
        return run
    finally:
        _stops.discard(profile.id)  # il «Ferma» vale per un solo giro
        lock.release()


def _saved_done(session: Session, profile_id: uuid.UUID, saved_id: uuid.UUID, name: str, alert: bool,
                run: SearchRun) -> None:
    """Fine di una ricerca salvata: ultima esecuzione e, se l'ha chiesto, l'avviso dei nuovi sopra la soglia."""
    row = session.get(SavedSearch, saved_id)
    if row is not None:  # eliminata mentre girava: niente da aggiornare
        row.last_run_at = datetime.now(UTC)
        session.add(row)
        session.commit()
    if alert and run.above_threshold > 0:
        n = run.above_threshold
        notify(session, profile_id, "sopra_soglia",
               f"«{name}»: {n} annunc{'io nuovo adatto' if n == 1 else 'i nuovi adatti'} a te", None, link="/annunci")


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


def _pending_task(session: Session, kind: str, profile_id: uuid.UUID,
                  saved_search_id: uuid.UUID | None = None, *, same_saved: bool = False) -> tasks.Task | None:
    """Con `same_saved` conta solo il task della stessa ricerca salvata (o senza): «Ripeti» su B non riceve quello di A."""
    pending = session.exec(select(tasks.Task).where(tasks.Task.kind == kind,
                                                    col(tasks.Task.status).in_(("queued", "running")))).all()
    want = str(saved_search_id) if saved_search_id else None
    return next((t for t in pending if t.payload.get("profile_id") == str(profile_id)
                 and (not same_saved or t.payload.get("saved_search_id") == want)), None)


def submit_search(session: Session, profile_id: uuid.UUID, saved_search_id: uuid.UUID | None = None) -> tasks.Task:
    """Una ricerca in coda per ricerca salvata: se ce n'è già una uguale (anche rimandata) si restituisce quella."""
    payload = {"profile_id": str(profile_id), **({"saved_search_id": str(saved_search_id)} if saved_search_id else {})}
    return (_pending_task(session, "search.run", profile_id, saved_search_id, same_saved=True)
            or tasks.submit("search.run", payload))


def _last_discovery(session: Session, profile_id: uuid.UUID) -> datetime | None:
    done = session.exec(select(tasks.Task).where(tasks.Task.kind == "discovery.run",
                                                 tasks.Task.status == "done")).all()  # una fallita non conta
    times = [t.created_at for t in done if t.payload.get("profile_id") == str(profile_id)]
    return max(times) if times else None


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _schedule_saved(session: Session, profile: Any, now: datetime, search_every: timedelta) -> None:
    """Le ricerche salvate che si ripetono da sole (F12): la più in ritardo, una alla volta."""
    every = {"automatica": search_every, "giornaliera": timedelta(days=1), "settimanale": timedelta(days=7)}
    due = [s for s in session.exec(select(SavedSearch).where(SavedSearch.profile_id == profile.id)).all()
           if s.frequency in every and (s.last_run_at is None or _aware(s.last_run_at) <= now - every[s.frequency])]
    if due and not _pending_task(session, "search.run", profile.id):
        oldest = min(due, key=lambda s: _aware(s.last_run_at) if s.last_run_at else datetime.min.replace(tzinfo=UTC))
        tasks.submit("search.run", {"profile_id": str(profile.id), "saved_search_id": str(oldest.id), "auto": True})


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
            _schedule_saved(session, profile, now, search_every)
            if (tasks.is_registered("discovery.run") and build_query(profile).roles
                    and not _pending_task(session, "discovery.run", profile.id)):
                found = _last_discovery(session, profile.id)
                if found is None or _aware(found) <= now - discovery_every:
                    tasks.submit("discovery.run", {"profile_id": str(profile.id), "auto": True})


@auto_task
def run_search_task(payload: dict[str, Any]) -> dict[str, Any]:
    with Session(engine) as session:
        profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
        if profile is None:
            return {"saltata": "profilo eliminato"}
        saved = None
        if payload.get("saved_search_id"):
            saved = session.get(SavedSearch, uuid.UUID(payload["saved_search_id"]))
            if saved is not None and saved.profile_id != profile.id:
                saved = None  # mai la ricerca di un altro profilo
            if saved is None:  # cancellata mentre era in coda: niente ricerca «generica» al suo posto
                return {"saltata": "ricerca salvata eliminata", "note": "La ricerca salvata non esiste più: saltata"}
        run = run_search(session, profile, saved) if saved else run_search(session, profile)
        from searchjob.actions.service import (
            expect_search,  # ricerca riuscita ma senza annunci: va segnalato
        )

        expect_search(session, user_id=profile.owner_id, profile_id=profile.id, collected=run.collected,
                      errors=list(run.errors or []))
        _save_labels(session, profile.id)
        if run.status == "completata" and settings.SCHEDULE_SEARCH:
            _precompute_commute(session, profile)
        if run.status == "completata" and get_settings(session).auto_apply:
            from searchjob.applications import (
                schedule_auto_prepare,  # «Da solo»: prepara e invia
            )

            schedule_auto_prepare(profile.id)
        if run.status == "completata":
            from searchjob.applications import export_after_run

            export_after_run(session, profile.id)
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
