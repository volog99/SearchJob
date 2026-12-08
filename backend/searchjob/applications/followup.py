"""Solleciti (spec §8.5 e invio automatico §7): dopo N giorni senza risposta si prepara una bozza, da inviare con un
clic. Con «Da solo» attivo (`gate.auto_send_enabled`) parte da solo dopo 7 giorni lavorativi. Uno solo, mai un
secondo, solo dove la candidatura è partita per email, senza allegati, e mai a chi è escluso o ha chiesto di non
essere contattato."""

import logging
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, or_, update
from sqlmodel import Session, col, select

from searchjob import companies, mail
from searchjob.agent_errors import service as agent_errors
from searchjob.ai.runner import AllModelsFailed, automatic, run_role, unattended
from searchjob.applications import auto_cap_reached, claims, gate, sent_outcome
from searchjob.applications import mailer as mailer_mod
from searchjob.applications.accounts import pick_account
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.contacts.service import blocked_reason
from searchjob.core import clock, tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.core.errors import described
from searchjob.core.vault import vault
from searchjob.cv import check_fidelity
from searchjob.jobs.clean import posting_for_ai
from searchjob.jobs.models import Job, JobMatch
from searchjob.notifications.service import notify
from searchjob.privacy import Data
from searchjob.profiles import Sheet
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

log = logging.getLogger(__name__)
_last_check = 0.0
AUTO_WORKDAYS = 7  # giorni lavorativi senza risposta prima del sollecito automatico
AUTO_MAX_AGE = timedelta(days=30)  # più vecchie: niente invio da solo (accendendo «Da solo» non parte un'ondata)
AUTO_PER_ROUND = 3  # solleciti da solo per giro: gli altri al giro dopo
SENT_TO = "Email a "  # dettaglio dell'evento «inviata» (`quick_apply.deliver_email`)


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
    facts = [x for x in (*(s.name for s in sheet.skills), *(c.name for c in sheet.certificates),
                         *(a.nome for a in sheet.attestati)) if x]
    result = run_role("copywriter", {"compito": "sollecito", "annuncio": posting_for_ai(job.data if job else None),
                                     "inviata_il": sent, "fatti": facts[:12],
                                     "profilo": {"basics": sheet.basics.model_dump(exclude_none=True)}},
                      profile_id=profile.id, session=session, skills=["sollecito"], data=Data.PERSONAL_TEXT)
    text = "\n\n".join(p.strip() for p in result.get("paragraphs", []) if p.strip())
    if violations := check_fidelity(sheet, text):
        agent_errors.record(session, "copywriter", "bozza_non_fedele", "Sollecito: " + agent_errors.describe(violations),
                            profile_id=profile.id)
        raise ValueError("Bozza di sollecito non fedele alla scheda")
    return text


def _draft(session: Session, profile: Any, app: Application) -> bool:
    """Prepara e salva la bozza; dopo 3 bozze non riuscite si smette di spendere token."""
    failures = session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id,
                                                           ApplicationEvent.kind == "sollecito_non_riuscito")).all()
    if len(failures) >= MAX_DRAFT_ATTEMPTS:
        return False
    try:
        app.followup_draft = draft_followup(session, profile, app)
    except (AllModelsFailed, ValueError) as exc:
        session.add(ApplicationEvent(application_id=app.id, kind="sollecito_non_riuscito", detail=str(exc)[:200]))
        session.commit()
        return False  # si riprova al prossimo controllo
    session.add(app)
    session.add(ApplicationEvent(application_id=app.id, kind="sollecito_proposto"))
    session.commit()
    return True


@unattended()
def prepare_due_drafts(session: Session) -> int:
    prepared = 0
    for app in due_followups(session, datetime.now(UTC)):
        profile = session.get(Profile, app.profile_id)
        job = session.get(Job, app.job_id)
        if profile is None or job is None or blocker(session, profile, app, job, recipient(session, app, job)):
            continue  # a chi non si può scrivere non si prepara nemmeno la bozza (nessun token)
        if not _draft(session, profile, app):
            continue
        notify(session, app.profile_id, "sollecito", "Sollecito pronto da inviare",
               "Nessuna risposta da qualche giorno: la bozza è pronta", link=f"/candidature?app={app.id}")
        session.commit()
        prepared += 1
    return prepared


def recipient(session: Session, app: Application, job: Job | None) -> str | None:
    """L'indirizzo a cui è partita la candidatura (anche il referente); solo per il canale email."""
    if app.channel != "email":
        return None
    sent = session.exec(select(ApplicationEvent.detail).where(
        ApplicationEvent.application_id == app.id, ApplicationEvent.kind == "inviata")
        .order_by(col(ApplicationEvent.created_at).desc())).first()
    if sent and sent.startswith(SENT_TO):
        return sent.removeprefix(SENT_TO)
    return ((job.data if job else None) or {}).get("apply_email")


def blocker(session: Session, profile: Any, app: Application, job: Job, to: str | None, *,
            auto: bool = False) -> str | None:
    """Perché il sollecito non deve partire (`None` = può). Vale per il clic e per l'invio da solo; con `auto`
    anche truffa e preferite (§6.6), che decide il capo, l'interruttore riletto (spento mentre l'AI scrive la bozza)
    e il profilo vuoto (§13), prima di spendere token (revisione I11)."""
    if auto and not gate.auto_send_for(session, profile):
        return gate.SWITCHED_OFF
    if auto and gate.empty_profile(profile):
        return gate.EMPTY_PROFILE
    replies =session.exec(select(ApplicationEvent).where(
        ApplicationEvent.application_id == app.id, col(ApplicationEvent.kind).startswith("risposta_"))).all()
    if any(mail.asks_not_to_contact(None, e.detail, None) for e in replies):
        return "L'azienda ha chiesto di non essere ricontattata"
    if any(e.kind != "risposta_conferma" for e in replies):
        return "L'azienda ha già risposto"
    if reason := blocked_reason(session, profile.id, email=to):
        return reason
    company = gate.company_of(session, profile, job)
    if auto:
        match = session.get(JobMatch, job.id)
        if match is not None and match.scam_flags:
            return gate.SCAM_STOP
        if company is None:
            return gate.NO_COMPANY
        if companies.preferred(session, profile, company):
            return gate.PREFERRED
    if company is None:
        return None
    return companies.excluded(session, profile, company, job_applications=False, recontact=False)


def send_followup(session: Session, app: Application, text: str | None = None, *,
                  auto: bool = False) -> Application:
    """Invio una sola volta (claim atomico su `followup_sent_at`), senza allegati."""
    job = session.get(Job, app.job_id)
    to = recipient(session, app, job)
    if job is None or not to:
        raise FollowupError(409, "Questa candidatura non ha un indirizzo email: copia la bozza e invia tu")
    body = (text or app.followup_draft or "").strip()
    if not body:
        raise FollowupError(409, "Nessuna bozza di sollecito da inviare")
    profile = session.get(Profile, app.profile_id)
    account = pick_account(session, profile) if profile else None
    if profile is None or account is None:
        raise FollowupError(409, "Configura l'account email in Impostazioni")
    if reason := blocker(session, profile, app, job, to, auto=auto):  # ricontrollo subito prima dell'invio
        raise FollowupError(409, f"Sollecito non inviato: {reason}")
    claimed = session.execute(update(Application).where(Application.id == app.id,
                                                        Application.status == "inviata",  # mai dopo una risposta
                                                        Application.followup_sent_at == None)  # noqa: E711
                              .values(followup_sent_at=datetime.now(UTC)))
    session.commit()
    if claimed.rowcount != 1:  # type: ignore[attr-defined]
        raise FollowupError(409, "Sollecito già inviato o l'azienda ha già risposto")
    title = (job.data or {}).get("title") or "posizione"
    try:
        mailer_mod.mailer.send(account, vault.get_secret(f"smtp:{account.address}") or "", to,
                               f"Re: Candidatura: {title}", body, [])
    except mailer_mod.DeliveryUncertain:  # forse è partito: il segno resta, mai un secondo
        session.add(ApplicationEvent(application_id=app.id, kind="sollecito_incerto", detail=to))
        session.commit()
        raise FollowupError(502, "Il server di posta non ha confermato: il sollecito forse è partito e non si "
                                 "invia di nuovo. Controlla la posta inviata") from None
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


def workdays_since(sent: datetime, now: datetime) -> int:
    """Giorni da lunedì a venerdì passati dopo quello dell'invio, in ora di Roma (le festività contano)."""
    first, last = _rome(sent).date(), _rome(now).date()
    return sum((first + timedelta(days=i)).weekday() < 5 for i in range(1, (last - first).days + 1))


def _too_soon(session: Session, profile_id: Any, to: str) -> bool:
    """Ritmo per sito (§6.3): tra un invio e l'altro allo stesso dominio passa il tempo di serie, contando le
    candidature messe in coda e i solleciti già partiti."""
    host = to.rpartition("@")[2].lower().removeprefix("www.")
    gap = gate.limits_for(session).per_site_gap_min
    if claims.pace_wait(session, profile_id, host, gap) is not None:
        return True
    recent = session.exec(select(ApplicationEvent.detail).join(
        Application, col(Application.id) == col(ApplicationEvent.application_id)).where(
        Application.profile_id == profile_id,
        col(ApplicationEvent.kind).in_(("sollecito_inviato", "sollecito_incerto")),
        ApplicationEvent.created_at > datetime.now(UTC) - timedelta(minutes=gap))).all()
    return any((d or "").rpartition("@")[2].lower().removeprefix("www.") == host for d in recent)


def _send_one(session: Session, profile: Any, app: Application) -> bool:
    job = session.get(Job, app.job_id)
    to = recipient(session, app, job)
    if job is None or not to or blocker(session, profile, app, job, to, auto=True) \
            or _too_soon(session, profile.id, to):
        return False
    if not app.followup_draft and (auto_cap_reached(session) or not _draft(session, profile, app)):
        return False
    send_followup(session, app, auto=True)
    notify(session, app.profile_id, "sollecito", "Sollecito inviato", f"Email a {to}",
           link=f"/candidature?app={app.id}")
    session.commit()
    return True


def send_due_followups(session: Session, now: datetime | None = None) -> int:
    """Il sollecito di «Da solo»: solo con l'interruttore, nelle ore permesse e dopo aver letto le risposte."""
    now = now or datetime.now(UTC)
    if not gate.auto_send_enabled(session) or not gate.in_hours(gate.limits_for(session), now):
        return 0
    due = session.exec(select(Application).where(
        Application.status == "inviata", Application.channel == "email", Application.kind == "job",
        Application.sent_at >= now - AUTO_MAX_AGE,  # type: ignore[operator]
        Application.followup_sent_at == None)).all()  # noqa: E711
    due = [a for a in due if not sent_outcome.blocks_auto(a) and workdays_since(a.sent_at, now) >= AUTO_WORKDAYS]  # type: ignore[arg-type]
    read: dict[Any, bool] = {}
    sent = 0
    for app_id, profile_id in [(a.id, a.profile_id) for a in due]:
        if sent >= AUTO_PER_ROUND:
            break
        try:
            profile = session.get(Profile, profile_id)
            if profile is None or not gate.owner_is_admin(session, profile):  # interruttore dell'amministratore
                continue
            if profile_id not in read:
                read[profile_id] = False  # se la lettura fallisce, per questo profilo non parte nulla
                mail.read_replies(session, profile)
                read[profile_id] = True
            app = session.get(Application, app_id)
            if not read[profile_id] or app is None:
                continue
            session.refresh(app)  # la risposta appena letta può averla cambiata
            if app.status != "inviata" or not gate.auto_send_enabled(session):
                continue
            with automatic():
                sent += _send_one(session, profile, app)
        except Exception:  # noqa: BLE001 - l'errore resta su quella candidatura
            session.rollback()
            log.warning("Sollecito automatico saltato", exc_info=True)
    return sent


def poll_followups() -> None:
    global _last_check
    if time.monotonic() - _last_check < 3600:
        return
    _last_check = time.monotonic()
    with Session(engine) as session:
        send_due_followups(session)  # prima: ciò che parte da solo non chiede il clic
        prepare_due_drafts(session)


if settings.SCHEDULE_SEARCH:
    tasks.register_periodic(poll_followups)
