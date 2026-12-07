"""Promemoria di colloqui e scadenze (spec funzioni prima del collaudo §2.5, T5): un lavoro periodico, al massimo una
volta l'ora, che chiama `notify` con i tipi `colloquio` (entro 24 ore) e `scadenza` (annunci salvati, bozze e concorsi
seguiti entro i giorni di Impostazioni › Candidature). Da `notify` passano anche gli avvisi del sistema.

I solleciti (`applications/followup.py`) e gli obblighi (`obligations/service.py`) hanno già le loro notifiche:
qui non entrano. Testi brevi: titolo dell'annuncio, azienda e ora, mai dati del profilo."""

import logging
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session, col, select

from searchjob.applications.models import Application
from searchjob.core import clock
from searchjob.jobs import deadline_text, due_jobs
from searchjob.jobs.models import Job
from searchjob.notifications.models import Notification
from searchjob.notifications.service import notify, system_summary
from searchjob.settings.service import get_settings

log = logging.getLogger("searchjob")
AHEAD = timedelta(hours=24)
CLOSED = ("rifiutata", "ritirata", "archiviata")  # un colloquio di una candidatura chiusa non si ricorda
EVERY = 3600.0
DEADLINE_TOASTS = 2  # avvisi del sistema per scadenza in un giro; le altre in uno solo «Altri N»


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _sent(session: Session, profile_id: Any, kind: str, link: str) -> bool:
    """Un promemoria per colloquio (e ora) o per scadenza (e fase), anche oltre le 24 ore della deduplica."""
    return session.exec(select(Notification.id).where(Notification.profile_id == profile_id,
                                                      Notification.kind == kind, Notification.link == link)
                        ).first() is not None


def _job_name(job: Job | None) -> str:
    data = (job.data if job else None) or {}
    return " – ".join(x for x in (data.get("title") or "Candidatura", data.get("company")) if x)


def interview_reminders(session: Session, profile: Any, now: datetime) -> int:
    sent = 0
    apps = session.exec(select(Application).where(Application.profile_id == profile.id,
                                                  col(Application.interview_at).is_not(None),
                                                  col(Application.status).not_in(CLOSED))).all()
    for app in apps:
        at = _aware(app.interview_at)  # type: ignore[arg-type]
        if not now <= at <= now + AHEAD:
            continue
        link = f"/candidature?app={app.id}#colloquio-{at:%Y%m%dT%H%M}"  # nuova ora = nuovo promemoria
        if _sent(session, profile.id, "colloquio", link):
            continue
        local = at.astimezone(clock.ROME)
        day = "oggi" if local.date() == clock.today_rome(now) else "domani"
        name = _job_name(session.get(Job, app.job_id))
        if notify(session, profile.id, "colloquio", f"Colloquio {day} alle {local:%H:%M}: {name}",
                  f"Il {local:%d/%m/%Y} alle {local:%H:%M}.", link=link):
            sent += 1
    return sent


def deadline_reminders(session: Session, profile: Any, now: datetime) -> int:
    """Due promemoria al massimo per scadenza: quando entra nei giorni scelti e il giorno prima (o il giorno stesso)."""
    sent = 0
    for left, end, name, job in due_jobs(session, profile, now, get_settings(session).deadline_days):
        stage = "ultimo" if left <= 1 else "vicina"
        link = f"/annunci?annuncio={job.id}#scadenza-{stage}-{end.isoformat()}"
        if _sent(session, profile.id, "scadenza", link):
            continue
        if notify(session, profile.id, "scadenza", f"{deadline_text(left)}: {name}", f"Ultimo giorno: {end:%d/%m/%Y}.",
                  link=link, to_system=sent < DEADLINE_TOASTS):
            sent += 1
    if (more := sent - DEADLINE_TOASTS) > 0:  # le altre: un solo avviso del sistema, tutte restano in app
        system_summary(session, profile.id, "scadenza", f"Altri {more} annunci in scadenza", link="/annunci")
    return sent


def send_reminders(session: Session, profile: Any, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    return interview_reminders(session, profile, now) + deadline_reminders(session, profile, now)


_last_poll = 0.0


def poll_reminders() -> None:
    """Dal worker: al massimo una volta all'ora, per ogni profilo; un profilo con dati strani non ferma gli altri."""
    global _last_poll
    if _last_poll and time.monotonic() - _last_poll < EVERY:
        return
    _last_poll = time.monotonic()
    from searchjob.core.db import engine
    from searchjob.profiles.models import Profile

    with Session(engine) as session:
        for profile in session.exec(select(Profile)).all():
            now = datetime.now(UTC)
            for step in (interview_reminders, deadline_reminders):  # colloqui rotti non fermano le scadenze
                try:
                    step(session, profile, now)
                except Exception:  # noqa: BLE001 - il giro arriva agli altri passi e profili
                    session.rollback()
                    log.warning("Promemoria non inviati per un profilo", exc_info=True)


def _register() -> None:
    from searchjob.core import tasks
    from searchjob.core.config import settings

    if settings.SCHEDULE_SEARCH:
        tasks.register_periodic(poll_reminders)


_register()
