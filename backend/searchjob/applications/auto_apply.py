"""«Da solo» (spec ridisegno §5.0 A; invio diretto, decisione del capo del 07/12/2026): il motore invia senza chiedere.

Acceso in Impostazioni › Candidature (spento di serie, con un interruttore che dice «invia senza chiedere»; voto
minimo e tetto al giorno obbligatori), dopo ogni ricerca prepara le migliori con lo stesso percorso del clic su
«Candidatura veloce» (`quick_apply`: verifica di fedeltà, pseudonimizzazione verso l'AI cloud, tetto della spesa AI) e
subito dopo invia proprio quell'anteprima con `applications.send.send_preview`. Ogni invio finisce nel registro della
candidatura (evento «inviata», con l'ora) e in una notifica dell'app.
Se la fedeltà non passa, manca un dato, c'è un sospetto di truffa o servirebbe un documento d'identità, nulla parte:
la candidatura resta in «Conferma» con il motivo e arriva una notifica. I documenti d'identità non si allegano MAI.
"""

import logging
import threading
import time
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from searchjob.ai.runner import automatic
from searchjob.applications import auto_cap_reached, claims, export, gate, selector
from searchjob.applications import preview as preview_mod
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.quick_apply import IN_PROGRESS, _maybe_sent, quick_apply
from searchjob.applications.send import AUTO_USER, send_preview
from searchjob.applications.stops import StopCode, stop
from searchjob.core import clock, tasks
from searchjob.core.config import settings as app_config
from searchjob.insights.service import tune_min_vote
from searchjob.jobs import min_score_for_vote
from searchjob.jobs.models import Job, JobMatch, is_listing
from searchjob.notifications.service import notify
from searchjob.profiles.models import Profile

log = logging.getLogger(__name__)
EVENT = "preparata_da_solo"  # segno (uno per candidatura) sulla candidatura trattata dal motore: conta nel tetto
WAITING = "attesa_preferita"  # il segno di una preferita finché il capo non conferma: non conta nel tetto
ID_STOP = gate.ID_STOP
EMPTY_TITLE = "«Da solo» è fermo: il profilo è vuoto"
# Una passata alla volta: il tetto del giorno non si supera con lavori concorrenti. Vale dentro un solo processo: un
# riavvio durante una passata (o un secondo processo) lo fa sbagliare per difetto: il conto si fa sui segni `EVENT`
# già scritti, e quelli di una passata interrotta o parallela possono mancare.
_lock = threading.Lock()


_live_settings = gate.live_settings  # l'utente può cambiarle durante la passata


def _allowed(cfg: Any) -> bool:
    return bool(cfg.auto_apply and cfg.auto_apply_min_vote and cfg.auto_apply_daily_cap)


def _handled_today(session: Session, profile_id: uuid.UUID) -> int:
    since = clock.day_start()
    return len(session.exec(select(ApplicationEvent.id).join(Application, col(Application.id) == col(ApplicationEvent.application_id))
                            .where(Application.profile_id == profile_id, ApplicationEvent.kind == EVENT,
                                   ApplicationEvent.created_at >= since)).all()) + _confirmed_today(session, profile_id)


def _confirmed_today(session: Session, profile_id: uuid.UUID) -> int:
    """Le preferite in attesa che il capo ha confermato: contano il giorno in cui risultano inviate (§6.6), per
    ogni canale (anche il modulo, che diventa «inviata» più tardi, nel suo lavoro)."""
    waited = select(ApplicationEvent.application_id).where(ApplicationEvent.kind == WAITING)
    return len(session.exec(select(Application.id).where(
        Application.profile_id == profile_id, col(Application.id).in_(waited),
        col(Application.sent_at) >= clock.day_start())).all())


def _mark(session: Session, app: Application) -> None:
    """Un solo segno per candidatura (tetto contato una volta)."""
    if session.exec(select(ApplicationEvent.id).where(ApplicationEvent.application_id == app.id,
                                                      ApplicationEvent.kind == EVENT)).first() is None:
        session.add(ApplicationEvent(application_id=app.id, kind=EVENT))
        session.commit()


def _stay_in_confirm(session: Session, app: Application, reason: str, code: StopCode | None = None) -> None:
    """Nulla è partito: la candidatura aspetta in «Conferma» con il motivo, e si avvisa. `code`: il codice per
    «Andamento»; `None` lascia quello già scritto (`send._back`)."""
    if app.status != preview_mod.KIND:
        return  # già ferma in «serve intervento» con il suo motivo (e la sua notifica)
    app.reason, app.stop_code, app.updated_at = reason, code or app.stop_code, datetime.now(UTC)
    session.add(app)
    session.add(ApplicationEvent(application_id=app.id, kind="invio_non_riuscito", detail=reason))
    session.commit()
    notify(session, app.profile_id, "serve_intervento", "Una candidatura ha bisogno di te", reason,
           link=f"/candidature?app={app.id}")


def _wait_for_boss(session: Session, app: Application, reason: str) -> None:
    """Azienda preferita (§6.6): l'anteprima resta pronta, non è un errore e non conta nel tetto finché non parte. Resta
    in «anteprima» (non `stops.stop`, che la porterebbe a «pronta»), con il codice per «Andamento»."""
    for mark in session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id,
                                                            ApplicationEvent.kind == EVENT)).all():
        mark.kind = WAITING  # il segno torna a contare quando risulta inviata (`_confirmed_today`)
        session.add(mark)
    app.reason, app.stop_code, app.updated_at = reason, "azienda_preferita", datetime.now(UTC)
    session.add(app)
    session.commit()
    notify(session, app.profile_id, "pronta", "Candidatura pronta: serve la tua conferma", reason,
           link=f"/candidature?app={app.id}")


HAND_OVER = ("truffa", "documento_identita")  # fermate che il capo deve vedere; le altre di `before_prepare` no


def _hand_over(session: Session, profile: Any, job: Job, verdict: gate.GateVerdict) -> None:
    """La candidatura nasce già ferma in «Serve intervento», con il motivo e la notifica, senza preparare nulla."""
    app = Application(profile_id=profile.id, job_id=job.id, status="preparazione")
    session.add(app)
    try:
        session.commit()
    except IntegrityError:  # creata nel frattempo da un clic del capo: decide lui
        session.rollback()
        return
    stop(session, app, verdict.code or "altro", "; ".join(verdict.reasons))


def send_due(session: Session, profile: Any) -> list[Application]:
    """Prepara e invia le migliori che mancano, fino al tetto del giorno. Ritorna le candidature trattate."""
    with _lock:
        return _send_due(session, profile)


def _send_due(session: Session, profile: Any) -> list[Application]:
    if not gate.auto_send_for(session, profile):
        return []  # spento, un pezzo mancante (§6.3) o un profilo non dell'amministratore: la coda resta com'è
    cfg = _live_settings(session)
    if not _allowed(cfg):
        return []  # spento, o voto minimo/tetto mancanti: non si invia nulla
    limits = gate.limits_for(session)
    if not gate.in_hours(limits):
        return []  # notte o fine settimana: parte il mattino dopo, con il periodico (`poll_send_due`)
    if gate.empty_profile(profile):  # §13: nulla si prepara, ma il capo lo vede; `notify` non ripete entro 24 ore
        notify(session, profile.id, "serve_intervento", EMPTY_TITLE, gate.EMPTY_PROFILE, link="/profilo")
        return []
    room = limits.daily_cap - _handled_today(session, profile.id)
    if room <= 0:
        return []
    done = select(Application.job_id).where(Application.profile_id == profile.id)
    matches = session.exec(
        select(JobMatch).join(Job, col(Job.id) == col(JobMatch.job_id))
        .where(JobMatch.profile_id == profile.id, JobMatch.status != "scartato", is_listing(),
               JobMatch.score >= min_score_for_vote(limits.min_vote), col(JobMatch.job_id).not_in(done))
        .order_by(col(JobMatch.score).desc())).all()
    handled: list[Application] = []
    for match in matches:
        cfg = _live_settings(session)  # spento o tetto abbassato a metà passata: nessun altro invio
        if not _allowed(cfg) or _handled_today(session, profile.id) >= gate.limits_for(session).daily_cap:
            break
        if room <= 0 or auto_cap_reached(session):  # tetto del giorno o della spesa AI automatica
            break
        try:
            job = session.get(Job, match.job_id)
            verdict = gate.before_prepare(session, profile, job) if job is not None else None
            if job is not None and verdict is not None and verdict.code in HAND_OVER:
                _hand_over(session, profile, job, verdict)  # spec §3: «no» → «Serve intervento» con notifica
        except Exception:  # noqa: BLE001 - un annuncio rotto resta su quell'annuncio, il giro va avanti
            session.rollback()
            log.exception("Da solo: controllo prima di preparare non riuscito")
            continue
        if job is None or verdict is not None:
            continue  # nessun token, nessun segno, il tetto resta intero; azienda occupata o esclusa: salto e basta
        try:
            with automatic():
                # un sospetto di truffa o un documento d'identità richiesto fermano quick_apply in «Conferma»
                app = quick_apply(session, profile, match.job_id, user_email=AUTO_USER, auto=True)
            _mark(session, app)
            room -= 1
            handled.append(app)
            shown = preview_mod.latest(session, app) if app.status == preview_mod.KIND else None
            if shown is None:
                continue  # fermata da quick_apply, che ha già scritto il motivo e avvisato
            with automatic():  # il Selezionatore spende token: contano nel tetto della spesa automatica
                verdict = gate.pre(session, profile, app, shown)  # mai un documento d'identità senza la tua mano
                if verdict.code in gate.REWRITE:  # §4.7, §6.5: la lettera si rifà una volta, con le debolezze
                    again = selector.rewrite(session, profile, app, shown, verdict.reasons[1:])
                    if again is not None:
                        shown, verdict = again, gate.pre(session, profile, app, again)
            if verdict.code == "azienda_preferita":
                _wait_for_boss(session, app, "; ".join(verdict.reasons))
                room += 1
                continue
            if not gate.may_send(verdict):
                _stay_in_confirm(session, app, "; ".join(verdict.reasons), verdict.code)
                continue
            sent = send_preview(session, profile, app, shown.id, user_email=AUTO_USER)
            if sent.status != "inviata":
                # il modulo torna «in_compilazione» prima di `invio_in_corso`: è ancora nel browser, il claim resta (a
                # liberarlo quando il modulo finisce senza invio è `run_form`, tappa I4b)
                if sent.status not in IN_PROGRESS and not _maybe_sent(session, sent):
                    claims.release(session, sent.id)  # non è partito nulla: l'azienda torna libera
                _stay_in_confirm(session, sent, sent.reason or "L'invio non è partito")
        except Exception:  # noqa: BLE001 - l'errore resta su quell'annuncio, gli altri vanno avanti
            session.rollback()
            log.exception("Da solo: annuncio saltato per un errore")
            continue
    return handled


def run_prepare(payload: dict[str, Any]) -> dict[str, Any]:
    from searchjob.core.db import engine

    with Session(engine) as session:
        profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
        if profile is None:
            return {"saltata": "profilo eliminato"}
        done = send_due(session, profile)
        export.after_run(session, profile.id)  # con le candidature appena trattate
        return {"inviate": sum(a.status == "inviata" for a in done), "trattate": len(done),
                "ora": datetime.now(UTC).isoformat()}


def schedule(profile_id: Any) -> None:
    """Dopo una ricerca riuscita: se «Da solo» è acceso, si accoda il lavoro."""
    if tasks.is_registered("autoapply.prepare"):
        tasks.submit("autoapply.prepare", {"profile_id": str(profile_id)})


_last_tune = float("-inf")


def _tune_daily(session: Session) -> None:
    """Al massimo una volta al giorno; un errore resta qui e non ferma «Da solo»."""
    global _last_tune
    if time.monotonic() - _last_tune < 86400:
        return
    _last_tune = time.monotonic()
    try:
        tune_min_vote(session)
    except Exception:  # noqa: BLE001
        session.rollback()
        log.warning("Voto minimo non aggiornato", exc_info=True)


_last_poll = float("-inf")  # `time.monotonic()` può partire vicino a 0 dopo l'avvio: il primo giro non aspetta


def poll_send_due() -> None:
    """Una volta all'ora, nei giorni feriali e nelle ore permesse (§4.1): le candidature rimaste in coda dalle
    ricerche della notte o del fine settimana partono il mattino dopo. Spento finché manca un pezzo (§6.3)."""
    global _last_poll
    if time.monotonic() - _last_poll < 3600:
        return
    _last_poll = time.monotonic()
    from searchjob.core.db import engine

    with Session(engine) as session:
        if not gate.auto_send_enabled(session) or not gate.in_hours(gate.limits_for(session)):
            return
        _tune_daily(session)  # il voto minimo impara dagli esiti (§7), solo con «Da solo» attivo
        for profile in session.exec(select(Profile)).all():
            if gate.owner_is_admin(session, profile):  # l'interruttore è dell'amministratore, non di tutti
                schedule(profile.id)


tasks.register("autoapply.prepare", run_prepare)
if app_config.SCHEDULE_SEARCH:
    tasks.register_periodic(poll_send_due)
