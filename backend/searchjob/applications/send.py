"""«Conferma» (decisione del capo del 05/12/2026): l'unico passo che invia un'anteprima di «Candidatura veloce».

Invia proprio l'anteprima citata (destinatario, oggetto, testo, allegati salvati), una volta sola: un secondo clic
trova la candidatura già in invio o inviata e non fa nulla. Se l'invio non riesce per un motivo che si risolve
(cassaforte, account, limite del giorno, server di posta) l'anteprima resta e il motivo si vede nella finestra.
"""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session

from searchjob.applications import gate, stops
from searchjob.applications import preview as preview_mod
from searchjob.applications.accounts import pick_account
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.quick_apply import (
    CV_GONE,
    IN_PROGRESS,
    _claim,
    _limit_reason,
    attachment_documents,
    deliver_email,
    read_attachments,
)
from searchjob.applications.stops import StopCode
from searchjob.core.errors import described
from searchjob.core.vault import VaultLocked, vault
from searchjob.jobs.models import Job, JobMatch

log = logging.getLogger(__name__)
AUTO_USER = "Da solo"  # chi invia quando è il motore di «Da solo» (`auto_apply.send_due`)
NO_PREVIEW = "Questa candidatura non ha un'anteprima da inviare: premi di nuovo «Candidatura veloce»"


def is_auto(user_email: str) -> bool:
    """L'invio parte da «Da solo», non da un clic del capo: il cancello prima del clic è più severo (§6.1)."""
    return user_email == AUTO_USER
CHANGED = "L'anteprima è cambiata: riaprila e controllala prima di inviare"


class NothingToSend(Exception):
    """L'anteprima citata non è quella da inviare (o non ce n'è): non parte nulla."""


def _back(session: Session, app: Application, reason: str, code: StopCode = "errore") -> Application:
    """L'invio non è partito: si torna all'anteprima, con il motivo e il codice per «Andamento», per riprovare con
    «Conferma». Senza codice (`on_fail` di `deliver_email`, errore SMTP) vale `errore`."""
    app.status, app.reason, app.stop_code, app.updated_at = preview_mod.KIND, reason, code, datetime.now(UTC)
    session.add(ApplicationEvent(application_id=app.id, kind="invio_non_riuscito", detail=reason))
    session.add(app)
    session.commit()
    session.refresh(app)
    return app


def send_preview(session: Session, profile: Any, app: Application, preview_id: uuid.UUID, *,
                 user_email: str) -> Application:
    if app.sent_at is not None or app.status in (*IN_PROGRESS, "inviata"):
        return app  # già inviata o in invio (doppio clic): mai un secondo invio
    shown = preview_mod.latest(session, app)
    if app.status != preview_mod.KIND or shown is None:
        raise NothingToSend(NO_PREVIEW)
    if shown.id != preview_id:
        raise NothingToSend(CHANGED)
    if not _claim(session, app):
        return app  # un'altra richiesta l'ha presa un attimo prima
    try:
        return _send(session, profile, app, shown, user_email)
    except Exception as exc:  # qualsiasi errore imprevisto lascia la candidatura gestibile, mai bloccata
        session.rollback()
        session.refresh(app)
        if app.sent_at is not None:
            log.exception("Candidatura inviata, errore nel registro")
            return app
        log.exception("Invio dell'anteprima fermato da un errore imprevisto")
        return stops.stop(session, app, "errore", described("Errore imprevisto", exc))


def _send(session: Session, profile: Any, app: Application, shown: preview_mod.Preview,
          user_email: str) -> Application:
    job = session.get(Job, app.job_id)
    if job is None:
        return stops.stop(session, app, "annuncio_sparito", "Annuncio non più disponibile")
    if reason := _limit_reason(session, profile, app, session.get(JobMatch, app.job_id)):
        return _back(session, app, reason, "limite")  # i limiti valgono al momento dell'invio
    if shown.channel == "form":
        from searchjob.applications.forms import run as form_run

        # i file e la pagina del modulo dell'anteprima, anche se l'annuncio riletto ha un indirizzo nuovo
        return form_run.start_form_application(session, app, job, submit=True, url=shown.recipient,
                                               auto=is_auto(user_email))
    account = pick_account(session, profile)
    if account is None:
        return _back(session, app, "Configura l'account email in Impostazioni", "senza_canale")
    docs = attachment_documents(session, profile, shown.cv_document_id, shown.identity_document_ids)
    if docs is None or len(docs) != len(shown.attachments):  # un allegato dell'anteprima non c'è più
        return stops.stop(session, app, "errore", CV_GONE)
    try:
        password = vault.get_secret(f"smtp:{account.address}")
        attachments = read_attachments(docs)
    except VaultLocked:
        return _back(session, app, "Sblocca la cassaforte per inviare la candidatura", "cassaforte")
    if not password:
        return _back(session, app, "Manca la password dell'account email: inseriscila in Impostazioni", "senza_canale")
    if is_auto(user_email) and not gate.auto_send_for(session, profile):  # spento durante la preparazione o il
        return _back(session, app, gate.SWITCHED_OFF, "altro")  # Selezionatore: resta in «Conferma» (revisione I11)
    return deliver_email(session, profile, app, account, password, shown.recipient, shown.subject or "",
                         shown.body, attachments, user_email=user_email, on_fail=_back,
                         sent_by=stops.sender(is_auto(user_email)))
