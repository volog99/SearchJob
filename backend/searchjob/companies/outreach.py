"""Coda delle candidature spontanee (spec Candidature spontanee §2.2–2.3, §6).

Modalità B (bozze da approvare) o C (automatica, con intervalli casuali). Sempre attivi: tetto
giornaliero (controllato con un claim atomico, anche con due worker insieme), un invio per azienda ogni
6 mesi e blocco «non contattare», verificati al momento dell'invio. Errore SMTP → coda in pausa fino al
giorno dopo. Ogni invio crea una candidatura «Spontanea» (con un annuncio tecnico, source «spontanea»)."""

import random
import re
import uuid
from datetime import UTC, datetime, timedelta
from email.utils import parseaddr
from typing import Any, Literal
from zoneinfo import ZoneInfo

from sqlalchemy import func, update
from sqlmodel import Session, col, select

from searchjob.applications.models import Application
from searchjob.companies.exclusions import block, excluded
from searchjob.companies.letter import prepare_letter
from searchjob.companies.models import Company, CompanyContact, Outreach
from searchjob.companies.preferred import preferred
from searchjob.core.errors import described, friendly
from searchjob.jobs.models import Job
from searchjob.mail.imap import AlertMessage
from searchjob.mail.signals import BOUNCE_FROM as _BOUNCE_FROM
from searchjob.mail.signals import BOUNCE_SUBJECT as _BOUNCE_SUBJECT
from searchjob.mail.signals import STOP as _STOP
from searchjob.mail.signals import unquoted as _unquoted
from searchjob.notifications.service import notify
from searchjob.settings.service import get_settings, update_settings

ACTIVE = ("draft", "queued", "sending", "requeued", "manual", "intervento")
GAP_MINUTES = (3, 12)  # intervalli casuali tra un invio e l'altro (modalità C e approvazione)
FOLLOWUP_DAYS = 14
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
ROME = ZoneInfo("Europe/Rome")
# Solo caselle per candidature o generali, sul dominio dell'azienda (spec §124): mai PEC né persone.
# «lavora-con-noi», «lavora_con_noi», «lavoraconnoi»: separatori ammessi, ma non «lavorazioni» (un reparto).
_JOBS_BOX = re.compile(r"^(?:lavora(?:[-_.]?(?:con|insieme)[-_.]?(?:a[-_.]?)?noi)?|lavoro|jobs?|careers?|carriere|hr|risorse\.?umane|personale|selezione|"
                       r"recruit\w*|candidature|curricul\w*|cv)$")
_GENERAL_BOX = re.compile(r"^(?:info\w*|contatt\w*|contact\w*|segreteria|ufficio|office|amministrazione|"
                          r"azienda|direzione|mail|hello|ciao)$")
_PEC = re.compile(r"(?:^|\.)pec\.|legalmail|postacert|arubapec|cert\.", re.I)
_FREE_MAIL = {"gmail.com", "libero.it", "hotmail.com", "hotmail.it", "outlook.com", "outlook.it", "yahoo.com",
              "yahoo.it", "virgilio.it", "alice.it", "tiscali.it", "icloud.com", "live.com", "live.it", "tim.it",
              "fastwebnet.it", "email.it", "inwind.it", "aruba.it"}
class SendError(Exception):
    """Invio non riuscito (SMTP o limiti del provider): la coda va in pausa."""


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(UTC)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _rank(address: str, domain: str) -> int | None:
    local, _, host = address.lower().partition("@")
    if not domain or _PEC.search(host) or not (host == domain or host.endswith("." + domain)):
        return None
    return 0 if _JOBS_BOX.match(local) else 1 if _GENERAL_BOX.match(local) else None


def _email(session: Session, company: Company) -> str | None:
    """Casella «lavora con noi» o generale dell'azienda; nessuna se ci sono solo PEC, persone o altri domini."""
    domain = (company.domain or "").lower().removeprefix("www.")
    rows = session.exec(select(CompanyContact).where(CompanyContact.company_id == company.id,
                                                     CompanyContact.kind == "email")).all()
    from searchjob.contacts.service import (
        blocked_reason,  # «Non contattare» della rubrica
    )

    ranked = sorted((r, c.value) for c in rows if (r := _rank(c.value, domain)) is not None
                    and not blocked_reason(session, company.profile_id, email=c.value))
    return ranked[0][1] if ranked else None


def _has_form(session: Session, company: Company) -> bool:
    return session.exec(select(CompanyContact).where(CompanyContact.company_id == company.id,
                                                     CompanyContact.kind == "form")).first() is not None


def _schedule(items: list[Outreach], start: datetime, rng: random.Random) -> None:
    when = start
    for item in items:
        when += timedelta(minutes=rng.randint(*GAP_MINUTES), seconds=rng.randint(0, 59))
        item.scheduled_time = when


def _apply_window(session: Session, items: list[Outreach]) -> None:
    """Esperimento «fascia» attivo: ogni invio cade nella sua fascia (mattina o pomeriggio), 50/50 ripetibile."""
    from searchjob.insights.experiments import (
        SEED,
        active_experiment,
        gbhash,
        send_window,
    )

    if not get_settings(session).experiments_enabled or not items:
        return
    exp = active_experiment(session)
    if exp is None or exp.key != "fascia":
        if window := get_settings(session).default_send_window:  # fascia vincente applicata da una proposta
            start = min(i.scheduled_time for i in items if i.scheduled_time) or datetime.now(UTC)
            for item in items:
                item.scheduled_time = send_window(window, start) + ((item.scheduled_time or start) - start)
        return
    start = min(i.scheduled_time for i in items if i.scheduled_time) or datetime.now(UTC)
    for item in items:
        item.variant = "A" if gbhash(SEED, f"fascia:{item.company_id}") < 0.5 else "B"
        gap = (item.scheduled_time or start) - start  # gli intervalli casuali restano, dentro la fascia
        item.scheduled_time = send_window(exp.variants[item.variant].param, start) + gap


def enqueue(session: Session, profile: Any, company_ids: list[uuid.UUID], mode: Literal["B", "C"], *,
            now: datetime | None = None, rng: random.Random | None = None) -> list[Outreach]:
    now, rng = _now(now), rng or random.Random()
    created: list[Outreach] = []
    for company_id in company_ids:
        company = session.get(Company, company_id)
        if company is None or company.profile_id != profile.id or excluded(session, profile, company, now=now):
            continue
        busy = session.exec(select(Outreach).where(Outreach.company_id == company.id,
                                                   col(Outreach.status).in_(ACTIVE))).first()
        if busy:
            continue
        address = _email(session, company)
        if address is None:  # modulo o solo telefono: contatto a mano (l'Agente form si collegherà qui)
            channel = "form" if _has_form(session, company) else "manual"
            item = Outreach(company_id=company.id, profile_id=profile.id, channel=channel, status="manual")
        else:
            letter = prepare_letter(session, profile, company)
            item = Outreach(company_id=company.id, profile_id=profile.id, channel="email", recipient=address,
                            letter=letter.text, cv_document_id=letter.cv_document_id,
                            status=("draft" if mode == "B" else "queued") if letter.fidelity_ok else "intervento",
                            outcome=None if letter.fidelity_ok else letter.reason[:30])
        session.add(item)
        session.commit()  # la lettera dell'azienda successiva (AI) si prepara senza scritture aperte
        created.append(item)
    queued = [o for o in created if o.status == "queued"]
    _schedule(queued, now, rng)
    _apply_window(session, queued)
    session.commit()
    for item in created:
        session.refresh(item)
    return created


def approve(session: Session, profile: Any, outreach_ids: list[uuid.UUID], *, now: datetime | None = None,
            rng: random.Random | None = None) -> list[Outreach]:
    """Modalità B: «Invia selezionate» mette in coda le bozze scelte, con intervalli casuali."""
    items = [o for i in outreach_ids if (o := session.get(Outreach, i)) and o.profile_id == profile.id
             and o.status == "draft"]
    for item in items:
        item.status, item.confirmed = "queued", True  # il clic del capo vale come conferma (§6.6)
        session.add(item)
    _schedule(items, _now(now), rng or random.Random())
    session.commit()
    return items


def _claim(session: Session, item: Outreach, now: datetime, cap: int) -> bool:
    """Prende l'invio solo se è ancora in coda e il tetto del giorno non è raggiunto, in un'unica UPDATE."""
    start = now.astimezone(ROME).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(UTC)
    sent_today = (select(func.count()).select_from(Outreach)  # anche i rimbalzati: l'invio c'è stato
                  .where(Outreach.profile_id == item.profile_id,
                         col(Outreach.status).not_in(("skipped", "requeued", "queued")),
                         Outreach.claimed_at >= start).scalar_subquery())  # type: ignore[operator]
    result = session.exec(update(Outreach).where(  # type: ignore[call-overload]
        col(Outreach.id) == item.id, col(Outreach.status).in_(("queued", "requeued")), sent_today < cap)
        .values(status="sending", sent_at=now, claimed_at=now))
    session.commit()
    return result.rowcount == 1


def _record_application(session: Session, item: Outreach, company: Company, now: datetime) -> Application:
    job = Job(profile_id=item.profile_id, source="spontanea", url=f"https://{company.domain}" if company.domain else None,
              status="pronto", data={"title": "Candidatura spontanea", "company": company.name,
                                     "apply_email": item.recipient})
    session.add(job)
    session.flush()
    app = Application(profile_id=item.profile_id, job_id=job.id, kind="spontaneous", outreach_id=item.id,
                      channel=item.channel, status="inviata", sent_at=now,
                      sent_by="capo" if item.confirmed else "da_solo")  # B: clic del capo; C: parte da sola
    session.add(app)
    if item.variant:
        from searchjob.insights.models import ApplicationVariant

        session.flush()
        session.add(ApplicationVariant(application_id=app.id, experiment="fascia", variant=item.variant))
    return app


def default_send(session: Session, profile: Any, item: Outreach, to: str) -> None:
    from searchjob.applications import mailer as mailer_mod
    from searchjob.applications.accounts import pick_account
    from searchjob.core.files import read_file
    from searchjob.core.vault import VaultLocked, vault
    from searchjob.documents.models import Document

    account = pick_account(session, profile)
    try:
        password = vault.get_secret(f"smtp:{account.address}") if account else None
    except VaultLocked:
        password = None
    if account is None or not password:
        raise SendError("Account email non configurato o cassaforte chiusa")
    attachments = []
    doc = session.get(Document, item.cv_document_id) if item.cv_document_id else None
    if doc is not None:
        attachments.append(mailer_mod.Attachment(doc.archive_name or "CV.pdf", read_file(doc.storage_path)))
    name = ((profile.sheet or {}).get("basics") or {}).get("name") or ""
    try:
        mailer_mod.mailer.send(account, password, to, f"Candidatura spontanea{' — ' + name if name else ''}",
                               item.letter, attachments)
    except Exception as exc:  # noqa: BLE001 - qualunque errore SMTP mette in pausa la coda
        raise SendError(friendly(exc)) from None


STUCK = timedelta(minutes=30)


def _recover_stuck(session: Session, now: datetime) -> None:
    """Un invio rimasto «sending» (crash a metà) va all'utente: potrebbe essere partito, mai un secondo invio."""
    stuck = session.exec(select(Outreach).where(Outreach.status == "sending",
                                                Outreach.claimed_at < now - STUCK)).all()  # type: ignore[operator]
    for item in stuck:
        item.status, item.outcome = "intervento", "invio interrotto: verifica"
        session.add(item)
    if stuck:
        session.commit()
        for profile_id in {i.profile_id for i in stuck}:
            notify(session, profile_id, "serve_intervento", "Candidature spontanee interrotte durante l'invio",
                   "Controlla nella posta inviata se sono partite prima di riprovare.", link="/aziende")


def _wait_for_boss(session: Session, item: Outreach, company: Company) -> None:
    """Azienda preferita (spec dell'invio §6.6): torna bozza da approvare, fuori dal tetto del giorno."""
    item.status, item.claimed_at, item.sent_at = "draft", None, None
    session.add(item)
    session.commit()
    notify(session, item.profile_id, "pronta", "Candidatura pronta: serve la tua conferma",
           f"{company.name} è tra le preferite: la candidatura spontanea aspetta «Invia selezionate»", link="/aziende")


def send_due(session: Session, now: datetime | None = None, *, send: Any = None) -> int:
    from searchjob.profiles.models import Profile

    now, send = _now(now), send or default_send
    _recover_stuck(session, now)
    cfg = get_settings(session)
    if cfg.spont_paused_until and _aware(cfg.spont_paused_until) > now:
        return 0
    due = session.exec(select(Outreach).where(col(Outreach.status).in_(("queued", "requeued")),
                                              Outreach.scheduled_time <= now)  # type: ignore[operator]
                       .order_by(col(Outreach.scheduled_time))).all()
    sent = 0
    for item in due:
        if not _claim(session, item, now, cfg.spont_daily_cap):
            continue  # già preso da un altro worker o tetto raggiunto
        session.refresh(item)
        profile, company = session.get(Profile, item.profile_id), session.get(Company, item.company_id)
        if profile is None or company is None:
            continue
        item.sent_at = None  # la regola dei 6 mesi non deve vedere questo stesso invio
        if reason := excluded(session, profile, company, now=now):
            item.status, item.outcome = "skipped", reason[:30]
            session.add(item)
            session.commit()
            continue
        if not item.confirmed and preferred(session, profile, company):
            _wait_for_boss(session, item, company)
            continue
        try:
            send(session, profile, item, item.recipient or "")
        except Exception as exc:  # noqa: BLE001 - SMTP o imprevisto: mai lasciare l'elemento «sending»
            tomorrow = (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
            item.status, item.retries, item.scheduled_time = "requeued", item.retries + 1, tomorrow
            session.add(item)
            update_settings(session, {"spont_paused_until": tomorrow})
            notify(session, item.profile_id, "serve_intervento", "Invio delle candidature spontanee in pausa",
                   f"{described('Invio non riuscito', exc).rstrip('.')}. Si riprende domani.", link="/aziende")
            break
        item.status, item.sent_at, item.followup_at = "sent", now, now + timedelta(days=FOLLOWUP_DAYS)
        session.add(item)
        app = _record_application(session, item, company, now)
        session.commit()
        from searchjob.contacts.ingest import record_sent

        record_sent(session, item.profile_id, item.recipient or "", "Candidatura spontanea", app.id)
        sent += 1
        _respace(session, item.profile_id, now)
        break  # un invio per giro: quelli in ritardo (PC spento, pausa) ripartono con nuovi intervalli
    return sent


def _respace(session: Session, profile_id: uuid.UUID, now: datetime) -> None:
    late = list(session.exec(select(Outreach).where(Outreach.profile_id == profile_id,
                                                    col(Outreach.status).in_(("queued", "requeued")),
                                                    Outreach.scheduled_time <= now)  # type: ignore[operator]
                             .order_by(col(Outreach.scheduled_time))))
    if late:
        _schedule(late, now, random.Random())
        for item in late:
            session.add(item)
        session.commit()


def handle_reply(session: Session, profile: Any, msg: AlertMessage) -> str | None:
    """Rimbalzo → contatto non valido e coda manuale; «non contattare» → blocco permanente."""
    text = f"{msg.subject}\n{msg.text}\n{msg.html}"
    name, address = parseaddr(msg.sender)
    sent = list(session.exec(select(Outreach).where(Outreach.profile_id == profile.id, Outreach.status == "sent")))
    if _BOUNCE_FROM.search(f"{name} {address}") or _BOUNCE_SUBJECT.search(msg.subject or ""):
        bounced = {e.lower() for e in _EMAIL.findall(text)}
        for item in sent:
            if item.recipient and item.recipient.lower() in bounced:
                item.status, item.outcome, item.sent_at = "manual", "email rimbalzata", None
                session.add(item)
                _close_application(session, item, "ritirata", "Email rimbalzata")
                from searchjob.contacts.ingest import mark_bounced

                mark_bounced(session, profile.id, item.recipient)
                for contact in session.exec(select(CompanyContact).join(Company, col(Company.id) == col(
                        CompanyContact.company_id)).where(CompanyContact.value == item.recipient,
                                                          Company.profile_id == profile.id)):
                    session.delete(contact)
                session.commit()
                from searchjob.agent_errors import service as agent_errors

                agent_errors.record(session, None, "destinatario_rimbalzato",
                                    "Candidatura spontanea inviata a un indirizzo rimbalzato", profile_id=profile.id)
                return "rimbalzo"
        return None
    address = address.lower()
    domain = address.rsplit("@", 1)[-1]
    body = msg.text or re.sub(r"<[^>]+>", " ", msg.html or "")
    if not _STOP.search(f"{msg.subject}\n{_unquoted(body)}"):
        return None
    for item in sent:
        recipient = (item.recipient or "").lower()
        company = session.get(Company, item.company_id)
        same_company = domain not in _FREE_MAIL and company is not None and domain == (company.domain or "").lower()
        if recipient and (recipient == address or same_company):
            if company is not None:
                block(session, profile, company, "do_not_contact")
            item.outcome = "non contattare"
            session.add(item)
            _close_application(session, item, "rifiutata", "Ha chiesto di non essere ricontattata")
            from searchjob.contacts.ingest import mark_do_not_contact

            for email in {recipient, address}:
                mark_do_not_contact(session, profile.id, email)
            session.commit()
            return "non_contattare"
    return None


def _close_application(session: Session, item: Outreach, status: str, reason: str) -> None:
    """Rimbalzo o «non contattare»: la candidatura si chiude, così non parte nessun sollecito."""
    for app in session.exec(select(Application).where(Application.outreach_id == item.id,
                                                      Application.status == "inviata")):
        app.status, app.reason = status, reason
        session.add(app)


def poll_outreach() -> None:
    from searchjob.core.db import engine

    with Session(engine) as session:
        send_due(session)


def _register() -> None:
    from searchjob.core import tasks
    from searchjob.core.config import settings

    if settings.SCHEDULE_SEARCH:
        tasks.register_periodic(poll_outreach)


_register()
