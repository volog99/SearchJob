"""Annunci in scadenza (spec otto funzioni §2.1): gli annunci salvati o con una candidatura in preparazione che
chiudono entro N giorni (giornata italiana) finiscono in «Da fare oggi». Data mancante o illeggibile: nessuna voce."""

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.applications.models import Application
from searchjob.core import clock
from searchjob.jobs.models import Job, JobMatch


class DeadlineItem(BaseModel):
    kind: str = "scadenza"
    text: str
    link: str


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def when(days: int) -> str:
    return "Scade oggi" if days == 0 else "Scade domani" if days == 1 else f"Scade tra {days} giorni"


def deadline_todo(session: Session, profile: Any, now: datetime, days: int | None) -> list[DeadlineItem]:
    return [DeadlineItem(text=f"{when(left)}: {name}", link=f"/annunci?annuncio={job.id}")
            for left, _, name, job in due_jobs(session, profile, now, days)]


def due_jobs(session: Session, profile: Any, now: datetime, days: int | None) -> list[tuple[int, date, str, Job]]:
    """Annunci salvati o con una bozza che chiudono entro `days` giorni: (giorni mancanti, fine, nome, annuncio).
    Li usano «Da fare oggi» e i promemoria (`notifications/reminders.py`)."""
    if not days or days <= 0:
        return []
    saved = select(JobMatch.job_id).where(JobMatch.profile_id == profile.id, JobMatch.status == "salvato")
    drafts = select(Application.job_id).where(Application.profile_id == profile.id,
                                              Application.status == "preparazione")
    jobs = session.exec(select(Job).where(Job.profile_id == profile.id,
                                          col(Job.id).in_(saved.union(drafts).scalar_subquery()))).all()
    today = now.astimezone(clock.ROME).date()
    found: list[tuple[int, date, str, Job]] = []
    for job in jobs:
        data = job.data or {}
        end = _day(data.get("expires_at"))
        if end is None or not 0 <= (left := (end - today).days) <= days:
            continue
        found.append((left, end, " – ".join(x for x in (data.get("title") or "Annuncio", data.get("company")) if x),
                      job))
    return sorted(found, key=lambda x: (x[0], x[2]))
