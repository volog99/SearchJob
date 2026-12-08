"""Candidatura veloce: il clic prepara l'anteprima, l'invio parte solo da «Conferma» (`applications.send`).

Si ferma in «serve intervento» se qualcosa non è sicuro. Il server MCP invia subito il materiale già mostrato e
confermato con il codice (`prepared`); il modulo in «approvazione» si compila e aspetta la conferma, come prima."""

import logging
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import or_, update
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from searchjob import monitor
from searchjob.ai.runner import AllModelsFailed
from searchjob.applications import mailer as mailer_mod
from searchjob.applications import preview as preview_mod
from searchjob.applications import privacy_note, stops
from searchjob.applications.accounts import pick_account
from searchjob.applications.letter import Letter, cited_of, write_letter
from searchjob.applications.mailer import Attachment
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.outside import PREFIX as outside_prefix
from searchjob.applications.snapshot import freeze
from searchjob.applications.stops import SentBy
from searchjob.core import audit, clock
from searchjob.core.errors import described
from searchjob.core.files import read_file
from searchjob.core.vault import VaultLocked, vault
from searchjob.cv import FidelityError
from searchjob.cv.service import draft_cv, save_cv
from searchjob.documents.models import Document
from searchjob.insights.experiments import Variant, assign, param_for
from searchjob.jobs.models import Job, JobContact, JobMatch, JobPosting
from searchjob.monitor import LinksEvent
from searchjob.notifications.service import notify
from searchjob.profiles import Sheet
from searchjob.profiles.contacts import effective_contacts
from searchjob.settings.service import get_settings

ID_REQUEST = re.compile(r"(copia|foto|scansione|allegare|inviare)[^.]{0,50}(documento d.identit|carta d.identit|passaporto)", re.I)


def link_alive(url: str) -> bool:
    """Vivo salvo 404/410, letto con le regole della ricerca: mai i portali vietati né gli indirizzi interni.

    Un sito che risponde 403/429 ai programmi, o che non si può leggere, non ferma la candidatura.
    """
    from searchjob.jobs import search, webpolicy

    try:
        if webpolicy.never_read(url):
            return True
    except ValueError:  # link malformato
        return True
    dead = search.link_dead(url)
    monitor.emit(LinksEvent, checked=1, dead=int(dead))
    return not dead


link_checker: Callable[[str], bool] = link_alive


def _event(session: Session, app: Application, kind: str, detail: str | None = None) -> None:
    session.add(ApplicationEvent(application_id=app.id, kind=kind, detail=detail))


def mail_failed(session: Session, app: Application, reason: str) -> Application:
    """L'email non è partita (errore SMTP): la candidatura passa al capo con il motivo."""
    return stops.stop(session, app, "errore", reason)


log = logging.getLogger(__name__)
STALE = timedelta(minutes=10)


def _claim(session: Session, app: Application) -> bool:
    """Passa atomicamente a «preparazione»: due richieste contemporanee non possono inviare entrambe."""
    result = session.execute(
        update(Application).where(Application.id == app.id, Application.status == app.status,
                                  Application.updated_at == app.updated_at)
        .values(status="preparazione", updated_at=datetime.now(UTC)))
    session.commit()
    session.refresh(app)
    return result.rowcount == 1  # type: ignore[attr-defined]


RESTARTABLE = ("serve_intervento", "pronta", preview_mod.KIND)  # anteprima: solo dal server MCP (`prepared`)
IN_PROGRESS = ("preparazione", "in_compilazione")
MAYBE_SENT = "Potrebbe essere già stata inviata: controlla sul sito o nella posta prima di inviarla di nuovo"


def _maybe_sent(session: Session, app: Application) -> bool:
    """Invio partito o un «Avanti» che può aver registrato la candidatura (`percorso_avviato`, spec dell'invio §4.4)."""
    return session.exec(select(ApplicationEvent).where(
        ApplicationEvent.application_id == app.id,
        col(ApplicationEvent.kind).in_(("invio_in_corso", "percorso_avviato")))).first() is not None


@dataclass(frozen=True)
class Prepared:
    """Lettera e CV di una candidatura via email, già verificati (fedeltà) e salvati."""
    letter: list[str]  # paragrafi, senza firma
    sheet: Sheet  # scheda adattata: firma e oggetto dell'email
    cv_document_id: uuid.UUID  # il PDF del CV nei documenti del profilo


def prepare_material(session: Session, profile: Any, job: Job, variant: Variant | None = None) -> Prepared:
    """Lettera e CV su misura per l'annuncio. La lettera si scrive prima del PDF del CV: se fallisce (fedeltà, AI)
    non resta nessun CV orfano. Solleva `FidelityError`, `AllModelsFailed` o `VaultLocked`."""
    posting = JobPosting.model_validate(job.data)
    ad_text = posting.description or job.raw_text or ""
    draft = draft_cv(session, profile, ad_text,  # in inglese se l'annuncio è in inglese
                     variante=param_for(session, variant, "cv_sommario"),
                     colonne=param_for(session, variant, "cv_colonne"))
    letter = write_letter(session, profile, posting, variante=param_for(session, variant, "lettera"))
    cv = save_cv(session, profile, draft, job_id=job.id)
    if cv.pdf_document_id is None:
        raise RuntimeError("Il PDF del CV non è stato salvato")
    return Prepared(letter, draft.tailored.sheet, cv.pdf_document_id)


def quick_apply(session: Session, profile: Any, job_id: uuid.UUID, *, user_email: str = "utente",
                accept_risk: bool = False, identity_document_ids: list[uuid.UUID] | None = None,
                confirmed: bool = False, resend: bool = False, prepared: Prepared | None = None,
                auto: bool = False) -> Application:
    """`prepared`: lettera e CV già mostrati all'utente (anteprima del server MCP); si inviano questi, senza
    prepararne altri, e la candidatura resta fuori dagli esperimenti A/B. `auto`: «Da solo» (spec dell'invio §4.1),
    il modulo prende sempre l'anteprima, qualunque sia `apply_mode`."""
    previous: str | None = None
    existing = session.exec(select(Application).where(Application.profile_id == profile.id,
                                                      Application.job_id == job_id)).first()
    job = session.get(Job, job_id)
    if job is None or job.profile_id != profile.id:
        raise LookupError("Annuncio non trovato")
    if existing:
        if existing.status == preview_mod.KIND and prepared is None:
            return existing  # anteprima pronta: la invia solo «Conferma» (`send.send_preview`)
        updated = existing.updated_at.replace(tzinfo=UTC) if existing.updated_at.tzinfo is None else existing.updated_at
        stale = existing.status in IN_PROGRESS and datetime.now(UTC) - updated > STALE
        if existing.status not in RESTARTABLE and not stale:
            return existing  # già inviata o in corso: mai un secondo invio
        if existing.sent_at is not None:
            return existing  # inviata davvero (es. l'azienda poi chiede documenti): mai un secondo invio
        if not resend and _maybe_sent(session, existing):  # l'invio era partito: serve la conferma esplicita
            if existing.reason != MAYBE_SENT:
                return stops.stop(session, existing, "esito_incerto", MAYBE_SENT)
            return existing
        previous = existing.status
        if not _claim(session, existing):
            return existing
        app = existing
    else:
        app = Application(profile_id=profile.id, job_id=job_id, status="preparazione")
        session.add(app)
        try:
            session.commit()
        except IntegrityError:  # doppio clic: l'altra richiesta ha già creato la candidatura
            session.rollback()
            return session.exec(select(Application).where(Application.profile_id == profile.id,
                                                          Application.job_id == job_id)).one()
    try:
        # l'approvazione vale solo per un modulo «pronto» già rivisto: accettare un rischio non salta la revisione
        approved = confirmed and previous == "pronta"
        return _run(session, profile, app, job, user_email, accept_risk, identity_document_ids, approved, prepared,
                    auto)
    except Exception as exc:  # qualsiasi errore imprevisto lascia la candidatura gestibile, mai bloccata
        session.rollback()
        session.refresh(app)
        if app.sent_at is not None:  # l'email è partita: resta «inviata», l'errore è solo nel registro
            log.exception("Candidatura inviata, errore nel registro")
            return app
        log.exception("Candidatura fermata da un errore imprevisto")
        return stops.stop(session, app, "errore", described("Errore imprevisto", exc))


def _limit_reason(session: Session, profile: Any, app: Application, match: JobMatch | None) -> str | None:
    """Limiti dello spec §8.4, di serie 3 al giorno e minimo 75 (spec dell'invio §6.3, scelta 2A). Il minimo vale
    solo per gli annunci valutati: uno mai valutato (senza punteggio o escluso dalle regole) non ha un voto da
    confrontare. Il tetto conta solo gli invii fatti da SearchJob, non quelli fatti fuori né gli stati corretti a mano."""
    app_settings = get_settings(session)
    scored = match is not None and not match.excluded_reasons
    if app_settings.min_apply_score is not None and scored and match.score < app_settings.min_apply_score:  # type: ignore[union-attr]
        return (f"Punteggio sotto la soglia minima per candidarsi ({app_settings.min_apply_score}): "
                "la cambi in Impostazioni › Candidature")
    if app_settings.daily_apply_cap is not None:
        today = clock.day_start()  # mezzanotte di Roma, non UTC (regola 57)
        # un invio vero di SearchJob lascia `invio_in_corso`: correggerne lo stato a mano non libera un posto
        started = select(ApplicationEvent.application_id).where(ApplicationEvent.kind == "invio_in_corso")
        sent = session.exec(select(Application.id).where(
            Application.profile_id == profile.id, Application.id != app.id,
            Application.sent_at >= today,  # type: ignore[operator]
            or_(col(Application.status_manual).is_(False), col(Application.id).in_(started)),  # corretto a mano
            col(Application.channel).not_like(f"{outside_prefix}%"))).all()
        if len(sent) >= app_settings.daily_apply_cap:
            return (f"Limite giornaliero di candidature raggiunto ({app_settings.daily_apply_cap}): "
                    "lo cambi in Impostazioni › Candidature")
    return None


def _run(session: Session, profile: Any, app: Application, job: Job, user_email: str, accept_risk: bool,
         identity_document_ids: list[uuid.UUID] | None, confirmed: bool = False,
         prepared: Prepared | None = None, auto: bool = False) -> Application:
    job_id = job.id
    posting = JobPosting.model_validate(job.data)
    match = session.get(JobMatch, job_id)
    if match and match.scam_flags and not accept_risk:
        return stops.stop(session, app, "truffa", "Possibile truffa: conferma per procedere")
    if reason := _limit_reason(session, profile, app, match):
        return stops.stop(session, app, "limite", reason)
    to, referent_name = posting.apply_email, None
    if auto:  # «Da solo»: il canale lo sceglie `choose_channel` (§4.2), con l'interruttore, prima di spendere token
        from searchjob.applications import (
            channel,  # import ritardato: channel → gate → questo modulo
        )

        rows = list(session.exec(select(JobContact).where(JobContact.job_id == job.id)).all())
        target = posting.model_copy(update={"apply_url": posting.apply_url or job.url})
        route = channel.choose_channel(session, target, rows, auto=True)
        if route == "a_mano":
            block = channel.by_hand(session, target, auto=True)
            return stops.stop(session, app, block.code, block.reason)
        if route == "email_referente" and (person := channel.referent(rows)) is not None:
            to, referent_name = person.person_email, " ".join(person.value.split())  # dati di terzi: solo in locale
    if posting.apply_channel == "form" and (posting.apply_url or job.url):
        from searchjob.applications.forms import run as form_run

        # in approvazione si compila e si aspetta, come prima; «Da solo» prende sempre l'anteprima (§4.1)
        if confirmed or (profile.apply_mode == "approvazione" and not auto):
            return form_run.start_form_application(session, app, job, submit=confirmed)
        return form_run.form_preview(session, profile, app, job)  # «manuale» (e ogni altro clic): anteprima
    if not to or (referent_name is None and posting.apply_channel != "email"):
        return stops.stop(session, app, "senza_canale",
                          "Annuncio senza email di candidatura: candidati dal link dell'annuncio")
    contacts = effective_contacts(profile)
    account = pick_account(session, profile)
    if account is None:
        return stops.stop(session, app, "senza_canale", "Configura l'account email in Impostazioni")
    if ID_REQUEST.search(job.raw_text or "") and not identity_document_ids:
        return stops.stop(session, app, "documento_identita",
                          "L'annuncio chiede un documento d'identità: conferma l'invio")
    if job.url and not link_checker(job.url):
        return stops.stop(session, app, "annuncio_sparito",
                          "L'annuncio non è più raggiungibile: verifica che sia ancora attivo")
    send_now = prepared is not None  # lettera e CV già mostrati e confermati col codice (server MCP)
    try:
        password = vault.get_secret(f"smtp:{account.address}")
        if prepared is None:
            variant = assign(session, app)  # esperimento A/B attivo (una variante per candidatura)
            prepared = prepare_material(session, profile, job, variant)
        else:
            variant = None  # lettera e CV già mostrati all'utente: si inviano quelli, fuori dagli esperimenti
        letter, sheet = prepared.letter, prepared.sheet
        docs = attachment_documents(session, profile, prepared.cv_document_id, identity_document_ids)
        if docs is None:
            return stops.stop(session, app, "errore", CV_GONE)
        attachments = read_attachments(docs) if send_now else []
    except VaultLocked:
        return stops.stop(session, app, "cassaforte", "Sblocca la cassaforte per inviare la candidatura")
    except FidelityError:
        return stops.stop(session, app, "fedelta",
                          "Il CV adattato o la lettera non hanno superato la verifica di fedeltà")
    except AllModelsFailed as exc:
        return stops.stop(session, app, "ai_non_disponibile", f"AI non disponibile: {exc}")
    if not password:
        return stops.stop(session, app, "senza_canale",
                          "Manca la password dell'account email: inseriscila in Impostazioni")
    name = (sheet.basics.name or "").strip()
    signature = "\n".join(x for x in (name, contacts.phone, contacts.email) if x)
    if referent_name:
        letter = greet(letter, referent_name)
    body = "\n\n".join(letter) + (f"\n\n{signature}" if signature else "")
    if auto:  # al primo contatto, la riga dell'informativa (§6.4): solo «Da solo» finché il testo è da confermare
        body = privacy_note.with_note(session, profile.id, to, body)
    subject = f"Candidatura: {posting.title or 'posizione aperta'}" + (f" — {name}" if name else "")
    if param_for(session, variant, "oggetto") == "ruolo_forza":
        strength = next((x for x in [*(s.name for s in sheet.skills), *(w.position for w in sheet.work)] if x), None)
        if strength:
            subject = f"Candidatura: {posting.title or 'posizione aperta'} — {strength}" + (f" — {name}" if name else "")
    if not send_now:  # il clic prepara soltanto: l'invio parte da «Conferma» con l'id di questa anteprima
        preview_mod.save(session, app, channel="email", recipient=to, subject=subject, body=body,
                         attachments=[attachment_name(d, i) for i, d in enumerate(docs)],
                         cv_document_id=prepared.cv_document_id, identity_document_ids=[d.id for d in docs[1:]],
                         kinds=["cv", *("identita" for _ in docs[1:])], cited=cited_of(letter))
        app.status, app.reason, app.channel, app.updated_at = preview_mod.KIND, None, "email", datetime.now(UTC)
        _event(session, app, preview_mod.KIND)
        session.add(app)
        session.commit()
        session.refresh(app)
        return app
    return deliver_email(session, profile, app, account, password, to, subject, body, attachments,
                         user_email=user_email, on_fail=mail_failed, sent_by=stops.sender(auto))


CV_GONE = "Il CV o un documento preparato non c'è più: premi «Riprova» per preparare tutto di nuovo"
_GREETING = re.compile(r"(?i)(gentil|spett|egreg|buongiorno|buonasera|salve|alla cortese|car[oaie]\b|dear\b)")


def greet(letter: list[str], name: str) -> Letter:
    """Saluto al referente con il suo nome, scritto in locale: il saluto generico della lettera si toglie. Le voci
    della scheda citate dal Copywriter restano (§6.5): senza, `gate.pre` fermerebbe sempre la lettera."""
    rest = letter[1:] if letter and len(letter[0]) <= 80 and _GREETING.match(letter[0].strip()) else letter
    out = Letter([f"Gentile {name},", *rest])
    out.cited = cited_of(letter)
    return out


def attachment_documents(session: Session, profile: Any, cv_document_id: uuid.UUID | None,
                         identity_document_ids: list[uuid.UUID] | None) -> list[Document] | None:
    """Il CV (primo) e i documenti d'identità scelti dall'utente; `None` se il CV non c'è più."""
    cv_doc = session.get(Document, cv_document_id) if cv_document_id else None
    if cv_doc is None or cv_doc.profile_id != profile.id:
        return None
    ids = [session.get(Document, x) for x in identity_document_ids or []]
    return [cv_doc, *(d for d in ids if d and d.profile_id == profile.id and d.category == "identita")]


def attachment_name(doc: Document, index: int) -> str:
    return doc.archive_name or ("CV.pdf" if index == 0 else doc.original_name)


def read_attachments(docs: list[Document]) -> list[Attachment]:
    """Legge i file cifrati (solleva `VaultLocked`): il CV in PDF, i documenti d'identità col loro tipo."""
    return [Attachment(attachment_name(d, i), read_file(d.storage_path),
                       "application/pdf" if i == 0 else (d.mime or "application/pdf")) for i, d in enumerate(docs)]


def deliver_email(session: Session, profile: Any, app: Application, account: Any, password: str, to: str,
                  subject: str, body: str, attachments: list[Attachment], *, user_email: str,  # noqa: ARG001  (non si salva più: audit sempre «Amministratore»)
                  on_fail: Callable[[Session, Application, str], Application], sent_by: SentBy) -> Application:
    """Invio vero: segno «invio in corso» salvato prima, poi «inviata», registro e storico della rubrica. Esito
    incerto (connessione persa dopo il DATA, spec dell'invio §4.6): il segno resta e decide il capo, mai `on_fail`,
    che rimetterebbe l'anteprima pronta per un secondo invio. `sent_by`: chi la invia, salvato con `sent_at`."""
    marker = ApplicationEvent(application_id=app.id, kind="invio_in_corso")  # salvato prima dell'invio
    session.add(marker)
    session.commit()
    try:
        mailer_mod.mailer.send(account, password, to, subject, body, attachments)
    except mailer_mod.DeliveryUncertain:
        log.warning("Candidatura %s: il server di posta non ha confermato l'invio", app.id)
        app.sent_by = sent_by  # forse partita: chi l'ha fatta partire si sa comunque («Andamento»)
        return stops.stop(session, app, "esito_incerto", MAYBE_SENT)
    except Exception as exc:  # errori SMTP: l'email non è partita, la candidatura resta da gestire
        session.delete(marker)
        return on_fail(session, app, described("Invio email non riuscito", exc))
    app.status, app.reason, app.sent_at, app.sent_by = "inviata", None, datetime.now(UTC), sent_by
    app.updated_at = app.sent_at
    app.attachments = [a.filename for a in attachments]
    session.add(app)
    session.commit()  # inviata: un errore dopo questo punto non permette un secondo invio
    try:  # la copia congelata viene dopo: se non si salva, l'invio resta valido (mai un secondo invio per un file)
        freeze(app, session.get(Job, app.job_id), attachments[0].data if attachments else None)
        session.add(app)
        session.commit()
    except Exception:
        session.rollback()
        log.warning("Copia del CV inviato non salvata per la candidatura %s", app.id, exc_info=True)
    _event(session, app, "inviata", f"Email a {to}")
    from searchjob.contacts.ingest import record_sent  # storico della rubrica

    record_sent(session, profile.id, to, subject, app.id)
    audit.record(session, "Amministratore", "candidatura_email", to, app.attachments,
                 {"job_id": str(app.job_id), "profile_id": str(profile.id)})
    job = session.get(Job, app.job_id)
    what = " · ".join(x for x in ((job.data or {}).get("title"), (job.data or {}).get("company")) if x) if job else ""
    notify(session, profile.id, "candidatura_inviata", f"Candidatura inviata: {what}" if what else "Candidatura inviata",
           f"Email a {to}", link=f"/candidature?app={app.id}")  # F23: avviso dopo ogni invio
    session.add(app)
    session.commit()
    session.refresh(app)
    return app
