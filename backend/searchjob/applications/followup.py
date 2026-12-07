"""Solleciti (spec §8.5): dopo N giorni senza risposta si prepara una bozza; l'invio è sempre un clic
dell'utente, una sola volta. Mai inviati in automatico."""

import time
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, or_, update
from sqlmodel import Session, col, select

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.runner import AllModelsFailed, run_role, unattended
from searchjob.applications import mailer as mailer_mod
from searchjob.applications.accounts import pick_account
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core import clock, tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.core.errors import described
from searchjob.core.vault import vault
from searchjob.cv import check_fidelity
from searchjob.jobs.clean import posting_for_ai
from searchjob.jobs.models import Job
from searchjob.notifications.service import notify
from searchjob.profiles import Sheet
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

_last_check = 0.0


class FollowupError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


MAX_DRAFT_ATTEMPTS = 3

SPONTANEOUS_FOLLOWUP_DAYS = 14


def followup_days(kind: str, current: Any) -> int:
    """Giorni dopo l'invio in cui si sollecita: per le spontanee il loro valore (uno solo), per le altre il normale."""
    if kind == "spontaneous":
        return int(current.spont_followup_days or SPONTANEOUS_FOLLOWUP_DAYS)
    return int(current.followup_days)


def due_followups(session: Session, now: datetime) -> list[Application]:
    """Candidature ancora «inviata» (nessuna risposta), senza bozza né sollecito, più vecchie del limite."""
    current = get_settings(session)
    limit = now - timedelta(days=followup_days("job", current))
    spontaneous = now - timedelta(days=followup_days("spontaneous", current))
    return list(session.exec(select(Application).where(
        Application.status == "inviata", Application.sent_at != None,  # noqa: E711
        col(Application.channel).not_like("fuori:%"),  # fatte fuori da SearchJob: niente solleciti automatici
        or_(and_(Application.kind != "spontaneous", Application.sent_at <= limit),
            and_(Application.kind == "spontaneous", Application.sent_at <= spontaneous)),
        Application.followup_draft == None,  # noqa: E711
        Application.followup_sent_at == None)).all())  # noqa: E711


def _rome(value: datetime) -> datetime:
    """Giorno di invio nell'ora di Roma (salvato in UTC; SQLite lo rende senza fuso)."""
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).astimezone(clock.ROME)


def draft_followup(session: Session, profile: Any, app: Application) -> str:
    job = session.get(Job, app.job_id)
    sheet = Sheet.model_validate(profile.sheet or {})
    sent = _rome(app.sent_at).strftime("%d/%m/%Y") if app.sent_at else None
    result = run_role("copywriter", {"compito": "sollecito", "annuncio": posting_for_ai(job.data if job else None),
                                     "inviata_il": sent, "profilo": {"basics": sheet.basics.model_dump(exclude_none=True)}},
                      profile_id=profile.id, session=session, skills=["sollecito"])
    text = "\n\n".join(p.strip() for p in result.get("paragraphs", []) if p.strip())
    if violations := check_fidelity(sheet, text):
        agent_errors.record(session, "copywriter", "bozza_non_fedele", "Sollecito: " + agent_errors.describe(violations),
                            profile_id=profile.id)
        raise ValueError("Bozza di sollecito non fedele alla scheda")
    return text


@unattended()
def prepare_due_drafts(session: Session) -> int:
    prepared = 0
    for app in due_followups(session, datetime.now(UTC)):
        profile = session.get(Profile, app.profile_id)
        failures = session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id,
                                                               ApplicationEvent.kind == "sollecito_non_riuscito")).all()
        if profile is None or len(failures) >= MAX_DRAFT_ATTEMPTS:
            continue  # dopo 3 bozze non riuscite si smette di spendere token
        try:
            app.followup_draft = draft_followup(session, profile, app)
        except (AllModelsFailed, ValueError) as exc:
            session.add(ApplicationEvent(application_id=app.id, kind="sollecito_non_riuscito", detail=str(exc)[:200]))
            session.commit()
            continue  # si riprova al prossimo controllo
        session.add(ApplicationEvent(application_id=app.id, kind="sollecito_proposto"))
        notify(session, app.profile_id, "sollecito", "Sollecito pronto da inviare",
               "Nessuna risposta da qualche giorno: la bozza è pronta", link=f"/candidature?app={app.id}")
        session.add(app)
        session.commit()
        prepared += 1
    return prepared


def send_followup(session: Session, app: Application, text: str | None = None) -> Application:
    """Invio con un clic, una sola volta (claim atomico su `followup_sent_at`)."""
    job = session.get(Job, app.job_id)
    to = (job.data if job else {}).get("apply_email")
    if not to:
        raise FollowupError(409, "Questa candidatura non ha un indirizzo email: copia la bozza e invia tu")
    body = (text or app.followup_draft or "").strip()
    if not body:
        raise FollowupError(409, "Nessuna bozza di sollecito da inviare")
    profile = session.get(Profile, app.profile_id)
    account = pick_account(session, profile) if profile else None
    if account is None:
        raise FollowupError(409, "Configura l'account email in Impostazioni")
    claimed = session.execute(update(Application).where(Application.id == app.id,
                                                        Application.status == "inviata",  # mai dopo una risposta
                                                        Application.followup_sent_at == None)  # noqa: E711
                              .values(followup_sent_at=datetime.now(UTC)))
    session.commit()
    if claimed.rowcount != 1:  # type: ignore[attr-defined]
        raise FollowupError(409, "Sollecito già inviato o l'azienda ha già risposto")
    title = (job.data if job else {}).get("title") or "posizione"
    try:
        mailer_mod.mailer.send(account, vault.get_secret(f"smtp:{account.address}") or "", to,
                               f"Re: Candidatura: {title}", body, [])
    except Exception as exc:  # invio non riuscito: si potrà riprovare
        session.execute(update(Application).where(Application.id == app.id).values(followup_sent_at=None))
        session.commit()
        raise FollowupError(502, described("Invio non riuscito", exc)) from None
    session.add(ApplicationEvent(application_id=app.id, kind="sollecito_inviato", detail=to))
    from searchjob.contacts.ingest import record_sent  # storico della rubrica

    record_sent(session, app.profile_id, to, f"Sollecito: {title}", app.id)
    session.commit()
    session.refresh(app)
    return app


def poll_followups() -> None:
    global _last_check
    if time.monotonic() - _last_check < 3600:
        return
    _last_check = time.monotonic()
    with Session(engine) as session:
        prepare_due_drafts(session)



if settings.SCHEDULE_SEARCH:
    tasks.register_periodic(poll_followups)
