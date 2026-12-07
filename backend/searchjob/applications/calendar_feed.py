"""Feed ICS del profilo (spec funzioni prima del collaudo §2.6): un calendario unico che si aggiorna da solo.

Colloqui (con la durata salvata, altrimenti un'ora), scadenze degli annunci salvati (concorsi compresi, che sono
annunci delle fonti `inpa` e `gu_concorsi`) e solleciti da fare. UID stabili per oggetto: il colloquio ha lo stesso
UID del .ics scaricato. Nel feed solo titolo, azienda, luogo e link interno: nessun dato del profilo."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlmodel import Session, col, select

from searchjob.applications.followup import SPONTANEOUS_FOLLOWUP_DAYS
from searchjob.applications.ics import (
    ROME,
    calendar,
    day_event,
    interview_uid,
    timed_event,
)
from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobMatch
from searchjob.settings.service import get_settings

PAST_DAYS = 90  # colloqui e scadenze già passati restano nel calendario per tre mesi
PRODID = "-//SearchJob//Calendario//IT"
# nome e frequenza di aggiornamento suggeriti alle app (Outlook classico, Thunderbird, Apple)
HEADER = ("X-WR-CALNAME:SearchJob", "X-WR-TIMEZONE:Europe/Rome", "REFRESH-INTERVAL;VALUE=DURATION:PT1H",
          "X-PUBLISHED-TTL:PT1H")


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)  # SQLite rende le date senza fuso


def _name(data: dict[str, Any]) -> str:
    return " — ".join(str(x) for x in (data.get("title") or "candidatura", data.get("company")) if x)


def _place(data: dict[str, Any]) -> str | None:
    value = data.get("comune") or data.get("location")
    return value if isinstance(value, str) else None


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _jobs(session: Session, ids: set[Any]) -> dict[Any, dict[str, Any]]:
    rows = session.exec(select(Job).where(col(Job.id).in_(ids))).all() if ids else []
    return {job.id: job.data or {} for job in rows}


def _interviews(session: Session, profile_id: Any, since: datetime, base: str) -> list[list[str]]:
    apps = session.exec(select(Application).where(Application.profile_id == profile_id,
                                                  col(Application.interview_at).is_not(None))).all()
    apps = [a for a in apps if a.interview_at and _utc(a.interview_at) >= since]
    jobs = _jobs(session, {a.job_id for a in apps})
    return [timed_event(interview_uid(a.id), f"Colloquio: {_name(jobs.get(a.job_id, {}))}", _utc(a.interview_at),
                        a.interview_minutes or 60, location=a.interview_location,
                        url=f"{base}/candidature?app={a.id}")
            for a in apps if a.interview_at]


def _deadlines(session: Session, profile_id: Any, since: date, base: str) -> list[list[str]]:
    saved = select(JobMatch.job_id).where(JobMatch.profile_id == profile_id, JobMatch.status == "salvato")
    events = []
    for job in session.exec(select(Job).where(Job.profile_id == profile_id,
                                              col(Job.id).in_(saved.scalar_subquery()))).all():
        data = job.data or {}
        end = _day(data.get("expires_at"))
        if end is not None and end >= since:
            events.append(day_event(f"scadenza-{job.id}@searchjob", f"Scadenza: {_name(data)}", end,
                                    location=_place(data), url=f"{base}/annunci?annuncio={job.id}"))
    return events


def _followups(session: Session, profile_id: Any, base: str) -> list[list[str]]:
    """Candidature inviate da SearchJob, ancora senza risposta né sollecito: il giorno in cui sollecitare."""
    current = get_settings(session)
    apps = session.exec(select(Application).where(
        Application.profile_id == profile_id, Application.status == "inviata", col(Application.sent_at).is_not(None),
        col(Application.followup_sent_at).is_(None), col(Application.channel).not_like("fuori:%"))).all()
    jobs = _jobs(session, {a.job_id for a in apps})
    events = []
    for a in apps:
        if a.sent_at is None:
            continue
        days = (current.spont_followup_days or SPONTANEOUS_FOLLOWUP_DAYS) if a.kind == "spontaneous" \
            else current.followup_days
        due = _utc(a.sent_at).astimezone(ROME).date() + timedelta(days=days)
        events.append(day_event(f"sollecito-{a.id}@searchjob", f"Sollecito: {_name(jobs.get(a.job_id, {}))}", due,
                                url=f"{base}/candidature?app={a.id}"))
    return events


def feed(session: Session, profile: Any, now: datetime | None = None, base: str | None = None) -> str:
    """Il calendario del profilo; `base` è l'indirizzo dell'interfaccia per i link (di serie `FRONTEND_HOST`)."""
    now = now or datetime.now(UTC)
    base = (base or settings.FRONTEND_HOST).rstrip("/")
    since = now - timedelta(days=PAST_DAYS)
    events = [*_interviews(session, profile.id, since, base),
              *_deadlines(session, profile.id, since.astimezone(ROME).date(), base),
              *_followups(session, profile.id, base)]
    return calendar(events, prodid=PRODID, extra=HEADER)
