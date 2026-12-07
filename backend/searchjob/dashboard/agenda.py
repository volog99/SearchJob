"""Agenda del Pannello (F54 dal critico R4): «Prossimo impegno» e «Poi, in agenda».

Impegni = colloqui fissati (`Application.interview_at`) e scadenze degli annunci salvati. Sola lettura, solo del
profilo, entro `HORIZON_DAYS` giorni; il più vicino è «Prossimo impegno», gli altri vanno in elenco per data."""

import uuid
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Literal

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.applications.models import Application, InterviewPrep
from searchjob.core import clock
from searchjob.jobs.models import Job, JobMatch

HORIZON_DAYS = 30
LATER = 5


class AgendaItem(BaseModel):
    kind: Literal["colloquio", "scadenza"]
    when: datetime  # l'ora del colloquio; per una scadenza la mezzanotte di Roma di quel giorno
    all_day: bool
    title: str
    link: str
    place: str | None = None
    application_id: uuid.UUID | None = None  # solo i colloqui
    job_id: uuid.UUID | None = None
    interview_minutes: int | None = None  # durata nota del colloquio
    end: datetime | None = None  # fine del colloquio, solo se la durata è nota
    prep_ready: bool = False  # la scheda «Prepara il colloquio» esiste già (solo i colloqui)


class AgendaOut(BaseModel):
    next: AgendaItem | None
    later: list[AgendaItem]


def _name(data: dict[str, Any]) -> str:
    return " – ".join(x for x in (data.get("title") or "Annuncio", data.get("company")) if x)


def _day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def agenda(session: Session, profile: Any, now: datetime | None = None) -> AgendaOut:
    now = now or datetime.now(UTC)
    limit = now + timedelta(days=HORIZON_DAYS)
    day_start = datetime.combine(clock.today_rome(now), time.min, tzinfo=clock.ROME).astimezone(UTC)  # inizio di oggi a Roma
    items: list[AgendaItem] = []
    for app in session.exec(select(Application).where(Application.profile_id == profile.id,
                                                      col(Application.interview_at).is_not(None))).all():
        when = app.interview_at.replace(tzinfo=UTC) if app.interview_at and app.interview_at.tzinfo is None \
            else app.interview_at
        if when is None or not day_start <= when <= limit:  # un colloquio di oggi già iniziato resta
            continue
        job = session.get(Job, app.job_id)
        items.append(AgendaItem(kind="colloquio", when=when, all_day=False, title=_name((job.data if job else None) or {}),
                                link=f"/candidature?app={app.id}", place=app.interview_location,
                                application_id=app.id, job_id=app.job_id, interview_minutes=app.interview_minutes,
                                end=when + timedelta(minutes=app.interview_minutes) if app.interview_minutes else None,
                                prep_ready=session.get(InterviewPrep, app.id) is not None))
    saved = select(JobMatch.job_id).where(JobMatch.profile_id == profile.id, JobMatch.status == "salvato")
    today = clock.today_rome(now)
    for job in session.exec(select(Job).where(Job.profile_id == profile.id, col(Job.id).in_(saved.scalar_subquery()))).all():
        end = _day((job.data or {}).get("expires_at"))
        if end is None or not 0 <= (end - today).days <= HORIZON_DAYS:
            continue
        stamp = datetime.combine(end, time.min, tzinfo=clock.ROME).astimezone(UTC)
        items.append(AgendaItem(kind="scadenza", when=stamp, all_day=True, title=_name(job.data or {}),
                                link=f"/annunci?annuncio={job.id}", job_id=job.id))
    # stesso giorno (di Roma): prima i colloqui con l'ora, poi le scadenze «tutto il giorno»
    items.sort(key=lambda i: (i.when.astimezone(clock.ROME).date(), i.all_day, i.when, i.title))
    return AgendaOut(next=items[0] if items else None, later=items[1:1 + LATER])
