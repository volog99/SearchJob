"""Esportazione delle candidature in Excel o CSV (spec dell'invio automatico, tappa I9). Stesse protezioni
dell'esportazione degli annunci (`jobs.export.table_file`). Resta sul PC: nessun dato va all'AI."""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from sqlmodel import Session, col, select

from searchjob import jobs
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core import clock, files
from searchjob.core.synced import is_synced
from searchjob.insights.models import ApplicationVariant
from searchjob.insights.service import CHANNELS
from searchjob.jobs import vote_from_score
from searchjob.jobs.models import Job, JobMatch
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

HEADERS = ["Inviata il", "Titolo", "Azienda", "Fonte", "Canale", "Voto", "Variante", "Stato", "Esito dell'invio",
           "Risposta", "Sollecito il", "Colloquio il", "Nota"]


def _day(value: datetime | None) -> str:
    if value is None:
        return ""
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).astimezone(clock.ROME).strftime("%d/%m/%Y")


def _row(session: Session, app: Application) -> list[Any]:
    job = session.get(Job, app.job_id)
    data = (job.data if job else None) or {}
    match = session.get(JobMatch, app.job_id)
    variant = session.get(ApplicationVariant, app.id)
    reply = session.exec(select(ApplicationEvent.kind).where(
        ApplicationEvent.application_id == app.id, col(ApplicationEvent.kind).startswith("risposta_"))
        .order_by(col(ApplicationEvent.created_at).desc())).first()
    channel = app.channel.removeprefix("fuori:")
    return [_day(app.sent_at), data.get("title") or "", data.get("company") or "", job.source if job else "",
            CHANNELS.get(channel, channel), vote_from_score(match.score) if match else "",
            f"{variant.experiment}: {variant.variant}" if variant and not variant.overridden else "",
            app.status.replace("_", " "), (app.outcome or "").replace("_", " "),
            reply.removeprefix("risposta_") if reply else "", _day(app.followup_sent_at), _day(app.interview_at),
            app.note or ""]


def export_applications(session: Session, profile: Any, fmt: Literal["xlsx", "csv"]) -> bytes:
    apps = session.exec(select(Application).where(Application.profile_id == profile.id)
                        .order_by(col(Application.created_at).desc())).all()
    return jobs.table_file("Candidature", HEADERS, [_row(session, a) for a in apps], fmt)


def blocked() -> bool:
    """La cartella dei dati è sincronizzata: il file in chiaro non si scrive."""
    return is_synced(files.FILES_DIR)


def remove_files(session: Session) -> None:
    """«Esporta dopo ogni giro» spento: via i file automatici, che sono in chiaro. Quelli scaricati restano."""
    for profile_id in session.exec(select(Profile.id)).all():
        try:  # un file aperto in Excel non ferma gli altri
            files.delete_file(f"{profile_id}/esportazioni/candidature.xlsx")
        except OSError:
            logging.getLogger("searchjob").warning("Esportazione delle candidature non cancellata", exc_info=True)


def after_run(session: Session, profile_id: uuid.UUID) -> None:
    """«Esporta dopo ogni giro»: riscrive `<profilo>/esportazioni/candidature.xlsx`, nella cartella del profilo (si
    cancella con lui). Un errore (file aperto in Excel, disco pieno) resta qui: il giro non si ferma."""
    try:
        profile = session.get(Profile, profile_id)
        if profile is None or not get_settings(session).export_after_run:
            return
        if blocked():  # cartella dei dati finita in una sincronizzata: via anche il file in chiaro già scritto
            files.delete_file(f"{profile.id}/esportazioni/candidature.xlsx")
            return
        files.save_file(f"{profile.id}/esportazioni/candidature.xlsx", export_applications(session, profile, "xlsx"),
                        encrypted=False)
    except Exception:  # noqa: BLE001
        session.rollback()
        logging.getLogger("searchjob").warning("Esportazione delle candidature non scritta", exc_info=True)
