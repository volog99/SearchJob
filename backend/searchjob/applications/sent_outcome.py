"""Esito salvato di un invio (spec dell'invio automatico §4.6, «Modello»): `Application.outcome`.

`status="inviata"` e `sent_at` si impostano al clic (tetto e ritmo); qui si salva il verdetto di `forms/outcome.py`
con il terzo segnale, l'email dell'azienda arrivata dopo il clic. `in_attesa` lo decide il periodico (`settle`):
email arrivata → `confermata`, 30 minuti senza → `incerto`. `incerto` avvisa il capo e blocca ogni nuovo invio
automatico di quella candidatura (`blocks_auto`, in `gate.pre`, `gate.final` e `forms/run.run_form`); decide il
capo. Anche `stops.stop(…, "esito_incerto", …)` lo segna: crash dopo il clic, clic dubbio, email persa dopo il DATA
(canale email, tappa I3: lì basta fermare con quel codice)."""

import logging
import time
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, col, select, update

from searchjob.applications import claims
from searchjob.applications.forms import outcome
from searchjob.applications.forms.outcome import Evidence, Verdict
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.notifications.service import notify

EMAIL_WINDOW = timedelta(minutes=30)
UNCERTAIN = "incerto"
# ogni risposta vera dell'azienda prova che la candidatura è arrivata (come `mail/replies._confirm_outside`)
RECEIPT = ("risposta_conferma", "risposta_colloquio", "risposta_rifiuto", "risposta_documenti")
TITLE = "Invio da verificare"
BODY = ("Il sito non ha confermato l'invio: verifica sul sito o nella posta se la candidatura è arrivata. "
        "SearchJob non la invia di nuovo da solo")
BLOCKED = ("L'invio precedente di questa candidatura non è confermato: decidi tu se è partita prima di inviarla "
           "di nuovo")


def blocks_auto(app: Application) -> bool:
    """Nessun invio automatico nuovo dopo un esito incerto: decide il capo («È partita» / «Invia di nuovo»)."""
    return app.outcome == UNCERTAIN


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)  # SQLite rilegge le date senza fuso


def _clicked_at(session: Session, app: Application) -> datetime | None:
    marks = session.exec(select(ApplicationEvent.created_at).where(
        ApplicationEvent.application_id == app.id, ApplicationEvent.kind == "invio_in_corso")).all()
    found = [_aware(m) for m in marks]
    if app.sent_at is not None:
        found.append(_aware(app.sent_at))
    return max(found) if found else None


def mark_clicked(session: Session, app: Application) -> None:
    """Clic su «Invia» partito (segno `invio_in_corso`) ma candidatura non «inviata» (sfida, crash): `sent_at`
    all'ora del segno, così tetto del giorno e ritmo la contano. Senza il segno (solo un «Avanti») resta vuoto."""
    if app.sent_at is None and (marks := session.exec(select(ApplicationEvent.created_at).where(
            ApplicationEvent.application_id == app.id, ApplicationEvent.kind == "invio_in_corso")).all()):
        app.sent_at = max(_aware(m) for m in marks)


def email_arrived(session: Session, app: Application) -> bool:
    """Una risposta dell'azienda (conferma, colloquio, rifiuto, documenti) dopo l'ultimo clic su «Invia»."""
    since = _clicked_at(session, app)
    if since is None:
        return False
    replies = session.exec(select(ApplicationEvent.created_at).where(
        ApplicationEvent.application_id == app.id, col(ApplicationEvent.kind).in_(RECEIPT))).all()
    return any(_aware(r) >= since for r in replies)


def _save(session: Session, app: Application, result: Verdict) -> None:
    app.outcome = result
    session.add(app)
    session.add(ApplicationEvent(application_id=app.id, kind="esito", detail=result))
    session.commit()
    if result == UNCERTAIN:
        notify(session, app.profile_id, "serve_intervento", TITLE, BODY, link=f"/candidature?app={app.id}")


def record(session: Session, app: Application, evidence: Evidence) -> Verdict:
    """Il verdetto al clic, con l'email già arrivata se c'è; salvato sulla candidatura."""
    email = True if email_arrived(session, app) else evidence.email
    result = outcome.verdict(Evidence(page=evidence.page, request=evidence.request, email=email))
    seen = {True: "sì", False: "no", None: "non ancora"}
    session.add(ApplicationEvent(application_id=app.id, kind="segnali", detail=(
        f"pagina di conferma {seen[evidence.page]} · richiesta di invio accettata {seen[evidence.request]} · "
        f"email dell'azienda {seen[email]}")))
    _save(session, app, result)
    return result


def settle(session: Session, *, now: datetime | None = None) -> int:
    """Le candidature `in_attesa`: confermate dall'email, incerte dopo 30 minuti senza. Quante ne ha decise."""
    now = now or datetime.now(UTC)
    decided = 0
    for app_id in session.exec(select(Application.id).where(Application.outcome == "in_attesa")).all():
        try:  # un errore resta su quella candidatura: le altre si decidono lo stesso
            app = session.get(Application, app_id)
            if app is None or app.outcome != "in_attesa":
                continue
            clicked = _clicked_at(session, app)
            if email_arrived(session, app):
                _save(session, app, "confermata")
            elif clicked is None or now - clicked >= EMAIL_WINDOW:
                _save(session, app, UNCERTAIN)
            else:
                continue
            decided += 1
        except Exception:  # noqa: BLE001
            session.rollback()
            logging.getLogger("searchjob").exception("Esito dell'invio non deciso")
    return decided


def decide(session: Session, app: Application, *, sent: bool) -> bool:
    """La decisione del capo su un esito incerto (§4.6, §8). Falso se non c'è nulla da decidere (doppio clic, invio
    in corso). «È partita»: confermata e inviata. Altrimenti la candidatura torna a lui, con l'azienda libera: i
    segni del vecchio invio restano, quindi per ripartire serve sempre una richiesta esplicita (`resend`)."""
    claimed = session.execute(update(Application).where(
        col(Application.id) == app.id, col(Application.outcome) == UNCERTAIN,
        col(Application.status).not_in(("preparazione", "in_compilazione"))).values(outcome=None))
    if claimed.rowcount != 1:  # type: ignore[attr-defined]
        session.rollback()
        return False
    session.refresh(app)
    if sent:
        mark_clicked(session, app)
        app.outcome, app.reason = "confermata", None
        app.sent_at = app.sent_at or datetime.now(UTC)
        if app.status in ("serve_intervento", "pronta", "anteprima"):
            app.status = "inviata"
    else:
        app.status, app.sent_at = "serve_intervento", None
        app.reason = "Hai detto che non è arrivata: controlla l'anteprima e inviala di nuovo"
    app.updated_at = datetime.now(UTC)
    session.add(app)
    session.add(ApplicationEvent(application_id=app.id, kind="esito_capo",
                                 detail="È partita" if sent else "Non è arrivata: invia di nuovo"))
    session.commit()
    if not sent:
        claims.release(session, app.id)
    session.refresh(app)
    return True


_last_poll = float("-inf")


def poll_outcomes() -> None:
    """Ogni 5 minuti (il worker chiama i periodici circa una volta al minuto)."""
    global _last_poll
    if time.monotonic() - _last_poll < 300:
        return
    _last_poll = time.monotonic()
    from searchjob.core.db import engine

    with Session(engine) as session:
        settle(session)


if settings.SCHEDULE_SEARCH:
    tasks.register_periodic(poll_outcomes)
