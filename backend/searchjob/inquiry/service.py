"""Servizio dell'indagine (spec indagine §3, §4.5, §6.3 «Incolla il testo»).

- `start`: ritorna subito. Conferma del costo accesa e `confirmed` falso → `in_attesa_conferma` con la stima e
  nessuna richiesta di rete; stessa sintesi già fatta con prove < 30 giorni → `pronta` (anche da un altro annuncio
  dello stesso profilo, mai tra profili); altrimenti `in_corso` con il lavoro `inquiry.run` (corsia `interactive`).
- `run_inquiry_task`: raccoglie solo i soggetti nuovi o scaduti (o tutti con «Aggiorna»), fino a 4 raccoglitori in
  parallelo, poi `relevance.apply`, salvataggio per soggetto, numerazione delle prove e sintesi. Lo stato di ogni
  fonte (anche `attesa_capo`) si vede mentre il lavoro gira. Contatori ed errori in variabili locali, assegnati alla
  fine (regola 10).
- La sintesi salva una fotografia (resoconto, prove numerate, fonti) nell'indagine: i numeri citati restano giusti
  anche se un'altra indagine rinnova le prove dello stesso soggetto, e le prove della persona spariscono con lei.
- `Inquiry.subject_ids` contiene le chiavi dei soggetti scelti (`Subject.key()`): la scelta vale anche prima della
  raccolta.
- Pulizia giornaliera: indagini e soggetti oltre 30 giorni, soggetti che nessuna indagine usa più.
Nei registri solo id e conteggi: mai estratti né nomi."""

import contextvars
import copy
import logging
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, delete, select

from searchjob.ai.runner import AllModelsFailed
from searchjob.core import tasks
from searchjob.core.clock import today_rome
from searchjob.core.tasks import Task
from searchjob.inquiry import collectors, handoff, relevance, subjects, synthesis
from searchjob.inquiry.collectors import local
from searchjob.inquiry.models import Inquiry, InquiryEvidence, InquirySubject
from searchjob.inquiry.policy import (
    COLLECT_SECONDS,
    EXCERPT_MAX,
    BlockedSites,
    InquiryLimiter,
    estimate,
    host_of,
    site_rule,
)
from searchjob.inquiry.types import (
    CollectContext,
    Collector,
    Evidence,
    InquiryEstimate,
    InquiryOut,
    Report,
    SourceStatus,
    Subject,
    SubjectKind,
    SubjectOut,
)
from searchjob.jobs import DdgsBackend, SearchBackend
from searchjob.jobs.models import Job
from searchjob.privacy import sanitize_external
from searchjob.settings.service import get_settings

log = logging.getLogger(__name__)

TASK_KIND = "inquiry.run"  # corsia `interactive`
CACHE_DAYS = 30
PARALLEL = 4  # raccoglitori insieme (il ritmo per sito lo tiene `InquiryLimiter`)
WAIT_SECONDS = COLLECT_SECONDS + 60  # tetto duro della raccolta: l'attesa del capo viene dopo (`handoff.run_pending`)
PASTE_MAX = 4000
NO_SUBJECT = "L'annuncio non dice chi assume: scrivi il nome dell'azienda nell'annuncio e riprova"
STOPPED = "L'indagine si è fermata per un errore imprevisto: riprova con «Aggiorna»"
INTERRUPTED = "L'indagine si è interrotta (forse SearchJob è stato chiuso): riprova con «Aggiorna»"
NOT_IN_INQUIRY = "Questo soggetto non fa parte dell'indagine"
PASTE_WAIT = "Aspetta la fine dell'indagine prima di incollare il testo"
PASTE_NOT_COLLECTED = "Prima avvia l'indagine su questo soggetto, poi incolla il testo"


class PasteNotAllowed(ValueError):
    """«Incolla il testo» solo a indagine finita (pronta o in errore) e su un soggetto già raccolto."""
_CATEGORIES = ["dipendenti", "clienti", "notizie", "community", "ufficiali", "annuncio"]
_RANK = {"certa": 0, "probabile": 1, "incerta": 2}

# Backend di ricerca per azienda e agenzia: lo sceglie lo strato API (`configure`), che compone i moduli; senza,
# ddgs (gratis). La persona usa sempre `DdgsBackend()`, mai questo.
_search_backend: Callable[[], SearchBackend] | None = None


def configure(*, search_backend: Callable[[], SearchBackend]) -> None:
    global _search_backend
    _search_backend = search_backend


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _engine() -> Any:
    from searchjob.core.db import engine

    return engine


def _fresh(row: InquirySubject, now: datetime) -> bool:
    return now - _aware(row.updated_at) < timedelta(days=CACHE_DAYS)


def _rows(session: Session, profile_id: uuid.UUID, keys: list[str]) -> dict[str, InquirySubject]:
    if not keys:
        return {}
    found = session.exec(select(InquirySubject).where(InquirySubject.profile_id == profile_id,
                                                      col(InquirySubject.subject_key).in_(keys))).all()
    return {row.subject_key: row for row in found}


def _find(session: Session, job_id: uuid.UUID) -> Inquiry | None:
    return session.exec(select(Inquiry).where(Inquiry.job_id == job_id)
                        .order_by(col(Inquiry.created_at).desc())).first()


def _snap(inquiry: Inquiry) -> dict[str, Any]:
    return dict(inquiry.report or {})


# --- lettura ------------------------------------------------------------------------------------------------


def _subjects_out(session: Session, job: Job, inquiry: Inquiry | None) -> list[SubjectOut]:
    found = subjects.subjects_for(session, job)
    keys = set(inquiry.subject_ids or []) if inquiry else set()
    rows = _rows(session, job.profile_id, [s.key() for s in found])
    return [SubjectOut(**s.model_dump(), included=s.key() in keys if keys else s.kind != "persona",
                       updated_at=rows[s.key()].updated_at if s.key() in rows else None) for s in found]


def _out(session: Session, job: Job, inquiry: Inquiry) -> InquiryOut:
    snap = _snap(inquiry)
    status, error, progress, detail = inquiry.status, inquiry.error, 0, ""
    if status == "in_corso":
        task = session.get(Task, inquiry.task_id) if inquiry.task_id else None
        if task is not None and task.status in ("done", "error"):  # lavoro finito senza aggiornare l'indagine
            status, error = "errore", INTERRUPTED
        elif task is not None:
            progress, detail = task.progress, task.detail or ""
    report = snap.get("report")
    return InquiryOut(
        status=status,  # type: ignore[arg-type]
        created_at=inquiry.created_at, updated_at=inquiry.updated_at, subjects=_subjects_out(session, job, inquiry),
        report=Report.model_validate(report) if report is not None else None,
        sources=[SourceStatus.model_validate(s) for s in snap.get("sources") or snap.get("live") or []],
        evidence=[Evidence.model_validate(e) for e in snap.get("evidence") or []],
        progress=progress, detail=detail, error=error, stale=bool(snap.get("stale")),
        estimate=InquiryEstimate.model_validate(inquiry.estimate) if inquiry.estimate else None)


def latest(session: Session, job_id: uuid.UUID) -> InquiryOut | None:
    """L'ultima indagine dell'annuncio, con avanzamento e fonti (anche `attesa_capo`) mentre il lavoro gira.
    Sola lettura: un lavoro interrotto si mostra come errore senza scrivere."""
    job = session.get(Job, job_id)
    inquiry = _find(session, job_id) if job else None
    return _out(session, job, inquiry) if job and inquiry else None


# --- avvio --------------------------------------------------------------------------------------------------


def _chosen(session: Session, job: Job, include_person: bool) -> list[Subject]:
    return [s for s in subjects.subjects_for(session, job) if include_person or s.kind != "persona"]


def _stale(chosen: list[Subject], rows: dict[str, InquirySubject], refresh: bool,
           inquiry_id: uuid.UUID | None) -> list[Subject]:
    """Soggetti da raccogliere: nuovi, oltre 30 giorni o con «Aggiorna». La persona si riusa solo dalla stessa
    indagine: le sue prove appartengono a una sola indagine e «Elimina» le toglie davvero."""
    now = _now()
    return [s for s in chosen if refresh or s.key() not in rows or not _fresh(rows[s.key()], now)
            or (s.kind == "persona" and (inquiry_id is None or rows[s.key()].inquiry_id != inquiry_id))]


def _reusable(session: Session, job: Job, current: Inquiry | None, chosen: list[Subject],
              rows: dict[str, InquirySubject]) -> InquiryOut | None:
    """Una sintesi già fatta sugli stessi soggetti, dopo l'ultima raccolta: si riusa senza rete né AI. Mai con
    testo incollato in attesa di un nuovo giudizio, e la fotografia di un altro annuncio si copia solo senza
    persona."""
    if current is not None and _snap(current).get("stale"):
        return None
    keys = [s.key() for s in chosen]
    with_person = any(s.kind == "persona" for s in chosen)
    newest = max(_aware(r.updated_at) for r in rows.values())
    candidates = session.exec(select(Inquiry).where(Inquiry.profile_id == job.profile_id,
                                                    Inquiry.status == "pronta")).all()
    for other in sorted(candidates, key=lambda i: (i.job_id != job.id, -_aware(i.updated_at).timestamp())):
        snap = _snap(other)
        if (sorted(other.subject_ids or []) != sorted(keys) or snap.get("report") is None or snap.get("stale")
                or _aware(other.updated_at) < newest):
            continue
        if other.job_id == job.id:
            return _out(session, job, other)
        if with_person:
            continue
        inquiry = current or Inquiry(profile_id=job.profile_id, job_id=job.id)
        inquiry.subject_ids, inquiry.status, inquiry.report = list(keys), "pronta", copy.deepcopy(snap)
        inquiry.estimate, inquiry.error, inquiry.updated_at = None, None, _now()
        session.add(inquiry)
        session.commit()
        return _out(session, job, inquiry)
    return None


def start(session: Session, job_id: uuid.UUID, *, include_person: bool = False, refresh: bool = False,
          confirmed: bool = False) -> InquiryOut:
    """Ritorna subito: `in_attesa_conferma` con la stima (conferma del costo accesa e `confirmed` falso: nessuna
    richiesta di rete), `in_corso` con il lavoro avviato, oppure `pronta` dalla cache (soggetti < 30 giorni)."""
    job = session.get(Job, job_id)
    if job is None:
        raise LookupError("Annuncio non trovato")
    current = _find(session, job_id)
    if current is not None and current.status == "in_corso" and _out(session, job, current).status == "in_corso":
        return _out(session, job, current)  # un solo lavoro alla volta per annuncio
    chosen = _chosen(session, job, include_person)
    if not chosen:
        return InquiryOut(status="errore", created_at=_now(), subjects=_subjects_out(session, job, None),
                          error=NO_SUBJECT, saved=False)
    if current is not None and current.status == "in_attesa_conferma":  # «Aggiorna» chiesto prima della conferma
        refresh = refresh or bool((current.estimate or {}).get("refresh"))
    keys = [s.key() for s in chosen]
    rows = _rows(session, job.profile_id, keys)
    now = _now()
    stale = _stale(chosen, rows, refresh, current.id if current else None)
    if not stale and (ready := _reusable(session, job, current, chosen, rows)) is not None:
        return ready
    inquiry = current or Inquiry(profile_id=job.profile_id, job_id=job.id)
    inquiry.subject_ids, inquiry.error, inquiry.updated_at = keys, None, now
    inquiry.estimate = {**estimate([s.kind for s in stale]).model_dump(), "refresh": refresh}
    if get_settings(session).confirm_ai_cost and not confirmed:
        inquiry.status = "in_attesa_conferma"
        session.add(inquiry)
        session.commit()
        return _out(session, job, inquiry)
    inquiry.status, inquiry.report = "in_corso", {"live": []}
    session.add(inquiry)
    session.commit()
    task = tasks.submit(TASK_KIND, {"inquiry_id": str(inquiry.id), "profile_id": str(job.profile_id),
                                    "refresh": refresh})  # dopo il commit
    inquiry.task_id = task.id
    session.add(inquiry)
    session.commit()
    log.info("Indagine %s avviata: %d soggetti, %d da raccogliere", inquiry.id, len(chosen), len(stale))
    return _out(session, job, inquiry)


# --- raccolta -----------------------------------------------------------------------------------------------


class _Browsers:
    """Un Chromium per thread (Playwright sync non passa tra thread), aperto al primo uso e chiuso a fine
    raccoglitore. Senza profilo, cookie né accesso: i raccoglitori aprono un contesto nuovo."""

    def __init__(self) -> None:
        self._local = threading.local()

    def get(self) -> Any:  # pragma: no cover - serve Chromium vero; i test usano il browser finto
        if getattr(self._local, "browser", None) is None:
            from playwright.sync_api import sync_playwright

            from searchjob.core.browser import in_use_scope, launch_chromium

            scope = in_use_scope()
            scope.__enter__()
            pw = sync_playwright().start()
            self._local.parts = (scope, pw)
            self._local.browser = launch_chromium(pw)
        return self._local.browser

    def close(self) -> None:
        browser = getattr(self._local, "browser", None)
        if browser is None:
            return
        scope, pw = self._local.parts  # pragma: no cover
        self._local.browser = None  # pragma: no cover
        for step in (browser.close, pw.stop, lambda: scope.__exit__(None, None, None)):  # pragma: no cover
            try:
                step()
            except Exception:  # noqa: BLE001 - chiusura «best effort»
                log.debug("Chromium dell'indagine non chiuso", exc_info=True)


def _nothing() -> None:
    return None


@dataclass
class CollectRun:
    """Ciò che serve a una raccolta: il contesto dei raccoglitori, la chiusura finale e quella da fare nel thread
    di ogni raccoglitore (il suo Chromium)."""

    ctx: CollectContext
    close: Callable[[], None] = _nothing
    after_each: Callable[[], None] = _nothing


ContextFactory = Callable[[Callable[[SourceStatus], None], Callable[[str], None]], CollectRun]


def default_context(on_status: Callable[[SourceStatus], None], report: Callable[[str], None]) -> CollectRun:
    """Contesto vero: `search` dal backend configurato (Tavily, Brave o ddgs), `search_person` sempre ddgs."""
    client = httpx.Client(timeout=20, follow_redirects=False)
    browsers = _Browsers()
    ctx = CollectContext(search=(_search_backend or DdgsBackend)(), search_person=DdgsBackend(), client=client,
                         browser=browsers.get, limiter=InquiryLimiter(), blocked=BlockedSites(),
                         deadline=time.monotonic() + COLLECT_SECONDS, report=report, on_status=on_status)
    return CollectRun(ctx, close=client.close, after_each=browsers.close)


def _run_collector(collector: Collector, subject: Subject,
                   run: CollectRun) -> tuple[list[Evidence], list[SourceStatus]]:
    """Un raccoglitore su un soggetto; un'eccezione (contro il contratto) resta su quella fonte."""
    try:
        evidence, statuses = collector.collect(subject, run.ctx)
        return list(evidence), list(statuses)
    except Exception as exc:  # noqa: BLE001 - un raccoglitore rotto non ferma gli altri
        log.warning("Indagine: raccoglitore %s non riuscito (%s)", collector.name, type(exc).__name__)
        return [], [SourceStatus(site=collector.name, status="errore", detail="lettura non riuscita")]
    finally:
        run.after_each()


class _Live:
    """Stato delle fonti mentre il lavoro gira, salvato con una sessione propria (il lavoro non tiene scritture
    aperte durante la raccolta)."""

    def __init__(self, inquiry_id: uuid.UUID, profile_id: uuid.UUID | None = None,
                 job_id: uuid.UUID | None = None) -> None:
        self.inquiry_id, self.profile_id, self.job_id = inquiry_id, profile_id, job_id
        self._lock = threading.Lock()
        self._sources: dict[str, dict[str, Any]] = {}
        self._asked: set[str] = set()

    def _ask_the_boss(self, site: str) -> None:
        """«Serve il tuo aiuto»: una notifica per sito, così il capo lo vede ovunque sia nell'app (T5)."""
        if self.profile_id is None or site in self._asked:
            return
        self._asked.add(site)
        try:
            from searchjob.notifications.service import notify

            with Session(_engine()) as s:
                notify(s, self.profile_id, "verifica_sito",
                       f"Serve il tuo aiuto: risolvi la verifica su {site} nella finestra aperta",
                       link=f"/annunci?annuncio={self.job_id}" if self.job_id else None)
        except Exception:  # noqa: BLE001 - l'avviso non deve fermare la raccolta
            log.debug("Indagine %s: avviso del controllo non creato", self.inquiry_id, exc_info=True)

    def __call__(self, status: SourceStatus) -> None:
        if status.status == "attesa_capo":
            self._ask_the_boss(status.site)
        with self._lock:
            self._sources[status.site] = status.model_dump(mode="json")
            live = list(self._sources.values())
            try:
                with Session(_engine()) as s:
                    row = s.get(Inquiry, self.inquiry_id)
                    if row is not None and row.status == "in_corso":
                        row.report = {**(row.report or {}), "live": live}
                        s.add(row)
                        s.commit()
            except Exception:  # noqa: BLE001 - l'avanzamento non deve fermare la raccolta
                log.debug("Indagine %s: stato delle fonti non salvato", self.inquiry_id, exc_info=True)


class _Progress:
    def __init__(self) -> None:
        self.value = 5

    def set(self, value: int, detail: str) -> None:
        self.value = value
        tasks.report(value, detail)

    def detail(self, detail: str) -> None:
        tasks.report(self.value, detail)


Collected = dict[str, tuple[list[Evidence], list[SourceStatus]]]


def _collect(stale: list[Subject], make_context: ContextFactory, live: _Live) -> Collected:
    pairs = [(s, c) for s in stale for c in collectors.COLLECTORS]
    results: dict[int, tuple[list[Evidence], list[SourceStatus]]] = {}
    if not pairs:
        return {s.key(): ([], []) for s in stale}
    progress = _Progress()
    progress.set(5, "Cerco nelle fonti")
    run = make_context(live, progress.detail)
    pool = ThreadPoolExecutor(max_workers=PARALLEL, thread_name_prefix="indagine")
    futures: dict[Future[tuple[list[Evidence], list[SourceStatus]]], int] = {}
    try:
        for i, (subject, collector) in enumerate(pairs):
            futures[pool.submit(contextvars.copy_context().run, _run_collector, collector, subject, run)] = i
        try:
            for done, future in enumerate(as_completed(futures, timeout=WAIT_SECONDS), 1):
                results[futures[future]] = future.result()
                for status in results[futures[future]][1]:
                    live(status)
                progress.set(5 + 75 * done // len(pairs), f"Cerco nelle fonti ({done}/{len(pairs)})")
        except TimeoutError:
            for i, (_subject, collector) in enumerate(pairs):
                if i not in results:
                    results[i] = ([], [SourceStatus(site=collector.name, status="errore", detail="tempo scaduto")])
        pool.shutdown(wait=False, cancel_futures=True)  # chi è in coda non parte mentre si aspetta il capo
        handed = _hand_over(run, progress)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
        run.close()
    out: Collected = {s.key(): ([], []) for s in stale}
    for i, (subject, _collector) in enumerate(pairs):  # nell'ordine dei raccoglitori, non di arrivo
        out[subject.key()][0].extend(results[i][0])
        out[subject.key()][1].extend(results[i][1])
    for key, evidence, status in handed:  # lo stato dopo il capo sostituisce il `bloccata` di quel sito
        if key in out:
            out[key][0].extend(evidence)
            statuses = out[key][1]
            statuses[:] = [status if s.site == status.site else s for s in statuses]
            if status not in statuses:
                statuses.append(status)
    return out


def _hand_over(run: CollectRun, progress: _Progress) -> list[tuple[str, list[Evidence], SourceStatus]]:
    """Passaggi al capo (scelta 3B) dopo la raccolta automatica, uno alla volta in questo thread: l'attesa del capo
    non tiene fermo un raccoglitore e non consuma la scadenza delle altre fonti."""
    if not run.ctx.handoffs:
        return []
    progress.set(80, "Aspetto il tuo controllo sui siti che bloccano la lettura")
    try:
        return handoff.run_pending(run.ctx)
    finally:
        run.after_each()  # il Chromium aperto in questo thread


def _dedup(items: list[Evidence]) -> list[Evidence]:
    seen: set[str] = set()
    kept = []
    for item in items:
        key = " ".join(item.excerpt.lower().split())
        if key not in seen:
            seen.add(key)
            kept.append(item)
    return kept


def _row_for(session: Session, profile_id: uuid.UUID, subject: Subject) -> InquirySubject:
    key = subject.key()
    query = select(InquirySubject).where(InquirySubject.profile_id == profile_id, InquirySubject.subject_key == key)
    row = session.exec(query).first()
    if row is not None:
        return row
    row = InquirySubject(profile_id=profile_id, subject_key=key, kind=subject.kind)
    try:
        with session.begin_nested():  # un altro lavoro può averlo appena creato
            session.add(row)
    except IntegrityError:
        row = session.exec(query).one()
    return row


def _save(session: Session, inquiry_id: uuid.UUID, profile_id: uuid.UUID, stale: list[Subject],
          collected: Collected) -> bool:
    """Prove e fonti dei soggetti raccolti; quelle della persona appartengono a questa indagine. False se
    l'indagine è stata eliminata nel frattempo (niente si salva)."""
    if session.get(Inquiry, inquiry_id) is None:
        return False
    now = _now()
    for subject in stale:
        found, statuses = collected.get(subject.key(), ([], []))
        kept = relevance.apply(subject, _dedup(found))
        row = _row_for(session, profile_id, subject)
        row.kind, row.updated_at = subject.kind, now
        row.sources = [s.model_dump(mode="json") for s in statuses]
        if subject.kind == "persona":
            row.inquiry_id = inquiry_id
        session.add(row)
        session.exec(delete(InquiryEvidence).where(col(InquiryEvidence.subject_id) == row.id))
        session.add_all(InquiryEvidence(subject_id=row.id, category=e.category, site=e.site[:255], url=e.url,
                                        title=e.title[:300], excerpt=e.excerpt, published_at=e.published_at,
                                        match=e.match, rating=e.rating) for e in kept)
    try:
        session.commit()
    except IntegrityError:  # indagine eliminata proprio adesso: la persona non resta senza indagine
        session.rollback()
        return False
    return True


def _order(item: Evidence) -> tuple[int, int, int]:
    return (_CATEGORIES.index(item.category), _RANK.get(item.match, 2), -(item.published_at or date.min).toordinal())


def _gather(session: Session, profile_id: uuid.UUID,
            chosen: list[Subject]) -> tuple[list[Evidence], list[SourceStatus]]:
    rows = _rows(session, profile_id, [s.key() for s in chosen])
    evidence: list[Evidence] = []
    sources: list[SourceStatus] = []
    for subject in chosen:
        row = rows.get(subject.key())
        if row is None:
            continue
        sources += [SourceStatus.model_validate(s) for s in row.sources or []]
        stored = session.exec(select(InquiryEvidence).where(InquiryEvidence.subject_id == row.id)).all()
        evidence += sorted((Evidence(category=e.category, site=e.site, url=e.url, title=e.title,  # type: ignore[arg-type]
                                     excerpt=e.excerpt, published_at=e.published_at, match=e.match,  # type: ignore[arg-type]
                                     rating=e.rating) for e in stored), key=_order)
    unique = list({(s.site, s.status, s.detail, s.url): s for s in sources}.values())
    return evidence, unique


def _local_signals(session: Session, job: Job) -> list[Evidence]:
    """Segnali dell'annuncio già calcolati (§4.2): non sono in `COLLECTORS`, li dà `collectors.local` (N1)."""
    return list(local.local_evidence(session, job))


def _run(session: Session, inquiry_id: uuid.UUID, refresh: bool, make_context: ContextFactory) -> dict[str, Any]:
    inquiry = session.get(Inquiry, inquiry_id)
    if inquiry is None or inquiry.status != "in_corso":
        return {"saltata": True}
    job = session.get(Job, inquiry.job_id)
    if job is None:
        return {"saltata": True}
    profile_id, keys = inquiry.profile_id, list(inquiry.subject_ids or [])
    every = subjects.subjects_for(session, job)
    chosen = [s for s in every if s.key() in keys]
    hidden = [s for s in every if s.kind == "persona" and s.key() not in keys]  # spenta: il nome si maschera lo stesso
    stale = _stale(chosen, _rows(session, profile_id, keys), refresh, inquiry_id)
    signals = _local_signals(session, job)
    session.commit()  # nessuna scrittura aperta durante la raccolta (le fonti si salvano con sessioni proprie)
    report: Report | None = None
    error: str | None = None
    evidence: list[Evidence] = []
    sources: list[SourceStatus] = []
    collected_at = _now()
    try:
        collected = _collect(stale, make_context, _Live(inquiry_id, profile_id, job.id)) if stale else {}
        if not _save(session, inquiry_id, profile_id, stale, collected):
            return {"saltata": True}
        found, sources = _gather(session, profile_id, chosen)
        collected_at = min((_aware(r.updated_at) for r in _rows(session, profile_id, keys).values()),
                           default=collected_at)
        found += signals
        evidence = [e.model_copy(update={"n": n}) for n, e in enumerate(found, 1)]
        tasks.report(85, "Scrivo il giudizio")
        report = synthesis.synthesize(session, chosen, [e for e in evidence if e.category != "annuncio"],
                                      [e for e in evidence if e.category == "annuncio"], profile_id=profile_id,
                                      hidden=hidden)
    except AllModelsFailed as exc:
        session.rollback()
        error = f"Il giudizio non è stato scritto: {exc}"[:300]
    except Exception as exc:  # noqa: BLE001 - l'errore resta sull'indagine, mai un lavoro «in corso» per sempre
        session.rollback()
        log.warning("Indagine %s ferma (%s)", inquiry_id, type(exc).__name__)
        error = STOPPED
    session.expire_all()
    inquiry = session.get(Inquiry, inquiry_id)
    if inquiry is None:  # eliminata durante il lavoro
        return {"saltata": True}
    inquiry.report = {"report": report.model_dump(mode="json") if report is not None else None,
                      "evidence": [e.model_dump(mode="json") for e in evidence],
                      "sources": [s.model_dump(mode="json") for s in sources],
                      "collected_at": collected_at.isoformat()}  # la pulizia a 30 giorni guarda questa data
    inquiry.status, inquiry.error, inquiry.updated_at = ("pronta" if error is None else "errore"), error, _now()
    session.add(inquiry)
    session.commit()
    log.info("Indagine %s: %d prove, %d fonti, %d frasi tolte", inquiry_id, len(evidence), len(sources),
             report.tolte if report else 0)
    return {"prove": len(evidence), "errore": error is not None}


def run_inquiry_task(payload: dict[str, Any], *, make_context: ContextFactory | None = None) -> dict[str, Any]:
    """Lavoro `inquiry.run`: raccolta (tetto `policy.COLLECT_SECONDS`, più l'attesa del capo), `relevance.apply`,
    sintesi, salvataggio. Mostra `attesa_capo` dalle chiamate a `CollectContext.on_status`."""
    with Session(_engine()) as session:
        return _run(session, uuid.UUID(payload["inquiry_id"]), bool(payload.get("refresh")),
                    make_context or default_context)


# --- «Incolla il testo», eliminazione, pulizia --------------------------------------------------------------


def _chunks(text: str, size: int = EXCERPT_MAX) -> list[str]:
    """Estratti da `size` caratteri al massimo, tagliati tra due parole."""
    out, current = [], ""
    for word in text.split():
        word = word[:size]
        if current and len(current) + 1 + len(word) > size:
            out.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    return [*out, current] if current else out


def paste(session: Session, job_id: uuid.UUID, *, site: str, url: str | None, text: str,
          kind: SubjectKind = "azienda") -> InquiryOut | None:
    """Testo copiato dal capo da una fonte bloccata (§6.3): stessi filtri delle prove (istruzioni per l'AI, vita
    privata, omonimi, nome della persona alla sintesi), estratti da 400 caratteri con la data di oggi. Il giudizio si
    rifà con «Rifai il giudizio» (un nuovo `start`, senza nuove ricerche)."""
    job = session.get(Job, job_id)
    inquiry = _find(session, job_id) if job else None
    if job is None or inquiry is None:
        return None
    subject = next((s for s in subjects.subjects_for(session, job)
                    if s.kind == kind and s.key() in (inquiry.subject_ids or [])), None)
    if subject is None:
        raise LookupError(NOT_IN_INQUIRY)
    if _out(session, job, inquiry).status not in ("pronta", "errore"):
        raise PasteNotAllowed(PASTE_WAIT)
    row = _rows(session, inquiry.profile_id, [subject.key()]).get(subject.key())
    if row is None or (subject.kind == "persona" and row.inquiry_id != inquiry.id):
        raise PasteNotAllowed(PASTE_NOT_COLLECTED)  # si aggiunge solo a prove già raccolte da questa indagine
    if url and not url.lower().startswith(("http://", "https://")):
        url = None  # solo link web: mai `javascript:` o file nella finestra
    cleaned, flags = sanitize_external(text[:PASTE_MAX])
    if any("istruzione" in f for f in flags):  # controllo sul testo intero: un'istruzione tagliata a metà non sfugge
        cleaned = synthesis.DISCARDED
    rule = site_rule(url or site)
    host = (host_of(url) if url else "") or site.strip()[:255]
    found = [Evidence(category=rule.category if rule else "community", site=host, url=url,  # type: ignore[arg-type]
                      excerpt=chunk, published_at=today_rome()) for chunk in _chunks(cleaned)]
    kept = relevance.apply(subject, found)
    row.sources =[*(s for s in row.sources or [] if s.get("site") != host),
                   SourceStatus(site=host, status="letta", url=url, detail="testo incollato").model_dump(mode="json")]
    session.add(row)
    session.add_all(InquiryEvidence(subject_id=row.id, category=e.category, site=e.site, url=e.url, excerpt=e.excerpt,
                                    published_at=e.published_at, match=e.match, rating=e.rating) for e in kept)
    snap = _snap(inquiry)
    old = [Evidence.model_validate(e) for e in snap.get("evidence") or []]
    start_n = max((e.n for e in old), default=0)
    added = [e.model_copy(update={"n": start_n + i}) for i, e in enumerate(kept, 1)]
    sources = [s for s in snap.get("sources") or [] if s.get("site") != host] + [row.sources[-1]]
    inquiry.report = {**snap, "evidence": [e.model_dump(mode="json") for e in old + added], "sources": sources,
                      "stale": True}
    inquiry.updated_at = _now()
    session.add(inquiry)
    session.commit()
    log.info("Indagine %s: %d estratti incollati", inquiry.id, len(added))
    return _out(session, job, inquiry)


def remove(session: Session, job_id: uuid.UUID) -> bool:
    """«Elimina indagine»: le prove della persona vanno via con l'indagine (CASCADE su `inquiry_id`)."""
    found = session.exec(select(Inquiry).where(Inquiry.job_id == job_id)).all()
    for inquiry in found:
        session.delete(inquiry)
    session.commit()
    return bool(found)


def cleanup(session: Session, now: datetime | None = None) -> int:
    """Indagini e soggetti oltre 30 giorni (prove della persona comprese) e soggetti che nessuna indagine usa più."""
    limit = (now or _now()) - timedelta(days=CACHE_DAYS)
    removed = 0
    for inquiry in session.exec(select(Inquiry)).all():
        collected = _snap(inquiry).get("collected_at")  # una sintesi rifatta o copiata non allunga la vita delle prove
        if _aware(inquiry.updated_at) < limit or (collected and datetime.fromisoformat(collected) < limit):
            session.delete(inquiry)
            removed += 1
    session.flush()
    used: set[tuple[uuid.UUID, str]] = {(i.profile_id, key) for i in session.exec(select(Inquiry)).all()
                                        for key in i.subject_ids or []}
    for row in session.exec(select(InquirySubject)).all():
        if _aware(row.updated_at) < limit or (row.profile_id, row.subject_key) not in used:
            session.delete(row)
            removed += 1
    session.commit()
    return removed


_last_cleanup = 0.0


def daily_cleanup() -> None:
    """Dal worker ogni minuto; lavora al massimo una volta al giorno."""
    global _last_cleanup
    if _last_cleanup and time.monotonic() - _last_cleanup < 86_400:
        return
    _last_cleanup = time.monotonic()
    with Session(_engine()) as session:
        removed = cleanup(session)
    if removed:
        log.info("Indagini: %d righe vecchie o orfane tolte", removed)


def _register() -> None:
    from searchjob.core.config import settings

    tasks.register(TASK_KIND, run_inquiry_task, lane="interactive")
    if settings.SCHEDULE_SEARCH:
        tasks.register_periodic(daily_cleanup)


_register()
