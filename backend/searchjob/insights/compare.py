"""Confronto fra due periodi di 14 giorni e avviso ogni 14 giorni (spec funzioni prima del collaudo §2.9). Locale.

Attività (trovati, analizzati, candidati): ultimi 14 giorni contro i 14 prima. Risposte e colloqui: coorti inviate
14–28 e 28–42 giorni fa, contati entro 14 giorni dall'invio, perché le risposte recenti sono ancora in attesa."""

import logging
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.insights.metrics import outcome, sent_applications
from searchjob.jobs.models import Job, JobMatch, is_listing
from searchjob.notifications.models import Notification
from searchjob.notifications.service import notify
from searchjob.profiles.models import Profile

WINDOW = timedelta(days=14)
_last_check = float("-inf")
log = logging.getLogger("searchjob")


class CompareRow(BaseModel):
    key: str
    current: int
    previous: int


class AndamentoComparison(BaseModel):
    reason: str | None = None
    rows: list[CompareRow]
    cohort_current: int  # inviate 14–28 giorni fa
    cohort_previous: int  # inviate 28–42 giorni fa


def _activity(session: Session, profile: Any, start: datetime, end: datetime) -> tuple[int, int, int]:
    found = list(session.exec(select(Job.id).where(Job.profile_id == profile.id, is_listing(),
                                                   col(Job.created_at) >= start, col(Job.created_at) < end)))
    matched = set(session.exec(select(JobMatch.job_id).where(JobMatch.profile_id == profile.id,
                                                             col(JobMatch.job_id).in_(found))))
    return len(found), len(matched), len(sent_applications(session, profile, start, end))


def _cohort(session: Session, profile: Any, start: datetime, end: datetime) -> tuple[int, int, int]:
    apps = sent_applications(session, profile, start, end)
    results = [outcome(session, a, end, within=WINDOW) for a in apps]
    return len(apps), sum(r.replied for r in results), sum(r.interview for r in results)


def compare(session: Session, profile: Any, end: datetime) -> AndamentoComparison:
    now = _activity(session, profile, end - WINDOW, end)
    before = _activity(session, profile, end - 2 * WINDOW, end - WINDOW)
    recent = _cohort(session, profile, end - 2 * WINDOW, end - WINDOW)
    older = _cohort(session, profile, end - 3 * WINDOW, end - 2 * WINDOW)
    pairs = [*zip(("trovati", "analizzati", "candidati"), now, before, strict=True),
             ("risposte", recent[1], older[1]), ("colloqui", recent[2], older[2])]
    return AndamentoComparison(rows=[CompareRow(key=k, current=a, previous=b) for k, a, b in pairs],
                      cohort_current=recent[0], cohort_previous=older[0],
                      reason=None if any(a or b for _, a, b in pairs) else
                      "Nessun annuncio e nessun invio negli ultimi 42 giorni.")


def send_reports(session: Session, *, now: datetime | None = None) -> int:
    """Ogni 14 giorni per profilo (si salta chi ha già l'avviso negli ultimi 13) e solo se c'è qualcosa da dire.
    Solo i conteggi dell'attività: l'avviso può uscire anche come avviso di sistema."""
    now, sent = now or datetime.now(UTC), 0
    for profile in session.exec(select(Profile)).all():
        profile_id = profile.id
        try:
            if session.exec(select(Notification).where(Notification.profile_id == profile_id,
                                                       Notification.kind == "andamento",
                                                       col(Notification.created_at) >= now - timedelta(days=13))).first():
                continue
            comparison = compare(session, profile, now)
            if comparison.reason:
                continue
            v = {r.key: r for r in comparison.rows}
            body = "\n".join(f"{label}: {v[k].current} (prima {v[k].previous})" for k, label in
                             (("trovati", "Annunci trovati"), ("candidati", "Candidature inviate"),
                              ("risposte", "Risposte"), ("colloqui", "Colloqui")))
            if notify(session, profile_id, "andamento", "Come va la ricerca: ultimi 14 giorni", body, link="/statistiche"):
                sent += 1
        except Exception:
            session.rollback()
            log.exception("Avviso di andamento non riuscito per il profilo %s", profile_id)
    return sent


def poll_reports() -> None:
    global _last_check
    if time.monotonic() - _last_check < 3600:
        return
    _last_check = time.monotonic()
    with Session(engine) as session:
        send_reports(session)


if settings.SCHEDULE_SEARCH:
    tasks.register_periodic(poll_reports)
