"""Feed ICS del profilo (spec funzioni prima del collaudo §2.6): un calendario unico che si aggiorna da solo.

Colloqui (con la durata salvata, altrimenti un'ora), scadenze degli annunci salvati (concorsi compresi, che sono
annunci delle fonti `inpa` e `gu_concorsi`) e solleciti da fare. UID stabili per oggetto: il colloquio ha lo stesso
UID del .ics scaricato. Nel feed solo titolo, azienda, luogo e link interno: nessun dato del profilo."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlmodel import Session, col, select

from searchjob.applications.followup import followup_days
from searchjob.applications.ics import (
    ROME,
    calendar,
    day_event,
    interview_uid,
    timed_event,
)
from searchjob.applications.models import Application
from searchjob.jobs.models import Job, JobMatch
from searchjob.settings.service import get_settings

PAST_DAYS = 90  # colloqui, scadenze e solleciti già passati restano nel calendario per tre mesi
CLOSED = ("rifiutata", "ritirata")  # candidature chiuse: il loro colloquio non si fa più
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
                                                  col(Application.interview_at).is_not(None),
                                                  col(Application.status).not_in(CLOSED))).all()
    apps = [a for a in apps if a.interview_at and _utc(a.interview_at) >= since]
    jobs = _jobs(session, {a.job_id for a in apps})
    return [timed_event(interview_uid(a.id), f"Colloquio: {_name(jobs.get(a.job_id, {}))}", _utc(a.interview_at),
                        a.interview_minutes or 60, location=a.interview_location,
                        url=f"{base}/candidature?app={a.id}")
            for a in apps if a.interview_at]


def _deadline_event(job: Job, end: date, base: str) -> list[str]:
    """La scadenza di un annuncio: stesso UID nel feed e nel .ics del singolo annuncio, così non si duplica."""
    data = job.data or {}
    return day_event(f"scadenza-{job.id}@searchjob", f"Scadenza: {_name(data)}", end, location=_place(data),
                     url=f"{base}/annunci?annuncio={job.id}")


def _deadlines(session: Session, profile_id: Any, since: date, base: str) -> list[list[str]]:
    saved = select(JobMatch.job_id).where(JobMatch.profile_id == profile_id, JobMatch.status == "salvato")
    events = []
    for job in session.exec(select(Job).where(Job.profile_id == profile_id,
                                              col(Job.id).in_(saved.scalar_subquery()))).all():
        end = _day((job.data or {}).get("expires_at"))
        if end is not None and end >= since:
            events.append(_deadline_event(job, end, base))
    return events


def deadline_ics(session: Session, profile: Any, job_id: Any, *, base: str) -> str | None:
    """«Aggiungi al calendario» di un annuncio o concorso: la sua scadenza come .ics di un solo evento.
    `None` se non c'è una scadenza leggibile; `LookupError` se l'annuncio non è del profilo."""
    job = session.get(Job, job_id)
    if job is None or job.profile_id != profile.id:
        raise LookupError(job_id)
    end = _day((job.data or {}).get("expires_at"))
    return calendar([_deadline_event(job, end, base.rstrip("/"))], prodid=PRODID) if end else None


def _followups(session: Session, profile_id: Any, since: date, base: str) -> list[list[str]]:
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
        due = _utc(a.sent_at).astimezone(ROME).date() + timedelta(days=followup_days(a.kind, current))
        if due >= since:
            events.append(day_event(f"sollecito-{a.id}@searchjob", f"Sollecito: {_name(jobs.get(a.job_id, {}))}", due,
                                    url=f"{base}/candidature?app={a.id}"))
    return events


def feed(session: Session, profile: Any, *, base: str, now: datetime | None = None) -> str:
    """Il calendario del profilo; `base` è l'indirizzo dell'app da cui arriva la richiesta (link degli eventi)."""
    now = now or datetime.now(UTC)
    base = base.rstrip("/")
    since = now - timedelta(days=PAST_DAYS)
    day = since.astimezone(ROME).date()
    events = [*_interviews(session, profile.id, since, base), *_deadlines(session, profile.id, day, base),
              *_followups(session, profile.id, day, base)]
    return calendar(events, prodid=PRODID, extra=HEADER)
