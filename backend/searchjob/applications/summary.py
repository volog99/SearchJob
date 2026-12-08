"""Riepilogo settimanale (spec §8.5): in app sempre, via email solo se attivato."""

import logging
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlmodel import Session, col, select

from searchjob.ai.runner import unattended
from searchjob.applications import mailer as mailer_mod
from searchjob.applications.accounts import pick_account
from searchjob.applications.ics import ROME
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core import clock, tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.core.vault import VaultLocked, vault
from searchjob.insights.weekly import weekly_comment
from searchjob.jobs import min_score_for_vote
from searchjob.jobs.models import Job, JobMatch
from searchjob.notifications.models import Notification
from searchjob.notifications.service import notify
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

WEEK = timedelta(days=7)
_last_check = 0.0


def weekly_summary(session: Session, profile: Any, since: datetime) -> dict[str, Any]:
    threshold = min_score_for_vote(get_settings(session).score_threshold)
    jobs = session.exec(select(Job).where(Job.profile_id == profile.id, Job.created_at >= since)).all()
    above = [m for j in jobs if (m := session.get(JobMatch, j.id)) and m.score >= threshold and not m.excluded_reasons]
    apps = session.exec(select(Application).where(Application.profile_id == profile.id)).all()
    sent = [a for a in apps if a.sent_at and _aware(a.sent_at) >= since]
    replies = session.exec(select(ApplicationEvent).where(col(ApplicationEvent.application_id).in_([a.id for a in apps]),
                                                          col(ApplicationEvent.kind).startswith("risposta_"),
                                                          ApplicationEvent.kind != "risposta_conferma",
                                                          ApplicationEvent.created_at >= since)).all() if apps else []
    now = datetime.now(UTC)
    upcoming = [a for a in apps if a.interview_at and _aware(a.interview_at) >= now]
    steps = [f"{n} candidatur{'a' if n == 1 else 'e'} da {what}" for n, what in (
        (sum(a.status == "pronta" for a in apps), "confermare"),
        (sum(a.status == "anteprima" for a in apps), "inviare (anteprima pronta, «Conferma»)"),
        (sum(a.status == "serve_intervento" for a in apps), "completare (serve il tuo intervento)"),
        (sum(bool(a.followup_draft) and not a.followup_sent_at and a.status == "inviata" for a in apps),
         "sollecitare (bozza pronta)")) if n]
    steps += [f"Colloquio il {_aware(a.interview_at).astimezone(ROME).strftime('%d/%m alle %H:%M')}" for a in upcoming]  # type: ignore[arg-type]
    return {"annunci_trovati": len(jobs), "sopra_soglia": len(above), "candidature_inviate": len(sent),
            "risposte": len(replies), "colloqui": len(upcoming), "prossimi_passi": steps}


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _text(s: dict[str, Any]) -> str:
    lines = [f"Annunci trovati: {s['annunci_trovati']} (sopra soglia: {s['sopra_soglia']})",
             f"Candidature inviate: {s['candidature_inviate']}", f"Risposte: {s['risposte']}",
             f"Colloqui in arrivo: {s['colloqui']}"]
    return "\n".join(lines + (["", "Prossimi passi:"] + [f"- {p}" for p in s["prossimi_passi"]] if s["prossimi_passi"] else []))


log = logging.getLogger(__name__)


@unattended()
def send_weekly_summaries(session: Session) -> int:
    """Una volta a settimana per profilo (si salta chi l'ha già ricevuto negli ultimi 6 giorni)."""
    now, sent = datetime.now(UTC), 0
    email = get_settings(session).weekly_summary_email
    for profile in session.exec(select(Profile)).all():
        recent = session.exec(select(Notification).where(Notification.profile_id == profile.id,
                                                         Notification.kind == "riepilogo",
                                                         Notification.created_at >= now - timedelta(days=6))).first()
        if recent:
            continue
        try:
            text = _text(weekly_summary(session, profile, now - WEEK))
            try:
                comment = weekly_comment(session, profile)  # 2–3 osservazioni dell'Assistente, solo aggregati
            except Exception:  # noqa: BLE001 - il riepilogo in app parte comunque, senza «Osservazioni»
                session.rollback()
                log.exception("Commento settimanale non riuscito per il profilo %s", profile.id)
                comment = None
            if comment:
                text += "\n\nOsservazioni:\n" + "\n".join(f"- {line}" for line in comment)
            notify(session, profile.id, "riepilogo", "Riepilogo della settimana", text, link="/candidature")
        except Exception:  # noqa: BLE001 - un profilo rotto non ferma il riepilogo degli altri (regola 8)
            session.rollback()
            log.exception("Riepilogo settimanale non riuscito per il profilo %s", profile.id)
            continue
        sent += 1
        account = pick_account(session, profile)
        if email and account:
            try:
                mailer_mod.mailer.send(account, vault.get_secret(f"smtp:{account.address}") or "", account.address,
                                       f"SearchJob: riepilogo settimanale — {profile.name}", text, [])
            except (VaultLocked, OSError, Exception):  # noqa: BLE001 - il riepilogo in app resta comunque
                continue
    return sent


def poll_weekly() -> None:
    """Il lunedì dalle 8: il controllo dei 6 giorni evita doppi invii."""
    global _last_check
    now = datetime.now(UTC).astimezone(clock.ROME)  # lunedì alle 8 in Italia (regola 57)
    if now.weekday() != 0 or now.hour < 8 or time.monotonic() - _last_check < 3600:
        return
    _last_check = time.monotonic()
    with Session(engine) as session:
        send_weekly_summaries(session)


if settings.SCHEDULE_SEARCH:
    tasks.register_periodic(poll_weekly)
