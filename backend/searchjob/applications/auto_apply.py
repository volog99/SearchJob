"""«Da solo» (flusso 8, decisione del capo del 06/12/2026): il motore PREPARA le candidature, non le invia.

Acceso in Impostazioni › Candidature (spento di serie), dopo ogni ricerca prepara l'anteprima delle migliori
(voto minimo e tetto al giorno sono impostazioni) con lo stesso percorso del clic su «Candidatura veloce»: verifica
di fedeltà, pseudonimizzazione verso l'AI cloud, nessun documento d'identità allegato. Ogni anteprima resta in attesa:
parte solo con «Conferma» su quell'invio (`applications.send.send_preview`). Zero invii senza il tuo ok.
"""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, col, select

from searchjob.ai.runner import automatic
from searchjob.applications import auto_cap_reached
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.quick_apply import quick_apply
from searchjob.core import clock, tasks
from searchjob.jobs.models import Job, JobMatch, is_listing
from searchjob.jobs.vote import min_score_for_vote
from searchjob.notifications.service import notify
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

log = logging.getLogger(__name__)
EVENT = "preparata_da_solo"  # segno sulla candidatura preparata dal motore: conta nel tetto del giorno


def _prepared_today(session: Session, profile_id: uuid.UUID) -> int:
    since = clock.day_start()
    return len(session.exec(select(ApplicationEvent.id).join(Application, col(Application.id) == col(ApplicationEvent.application_id))
                            .where(Application.profile_id == profile_id, ApplicationEvent.kind == EVENT,
                                   ApplicationEvent.created_at >= since)).all())


def prepare_due(session: Session, profile: Any) -> list[Application]:
    """Prepara le anteprime che mancano, dalla migliore, fino al tetto del giorno. Mai un invio."""
    cfg = get_settings(session)
    if not cfg.auto_apply:
        return []
    room = cfg.auto_apply_daily_cap - _prepared_today(session, profile.id)
    if room <= 0:
        return []
    done = select(Application.job_id).where(Application.profile_id == profile.id)
    matches = session.exec(
        select(JobMatch).join(Job, col(Job.id) == col(JobMatch.job_id))
        .where(JobMatch.profile_id == profile.id, JobMatch.status != "scartato", is_listing(),
               JobMatch.score >= min_score_for_vote(cfg.auto_apply_min_vote), col(JobMatch.job_id).not_in(done))
        .order_by(col(JobMatch.score).desc())).all()
    prepared: list[Application] = []
    for match in matches:
        if room <= 0 or auto_cap_reached(session):  # tetto del giorno o della spesa AI automatica
            break
        if match.scam_flags:
            continue  # il sospetto di truffa chiede un tuo clic: il motore non lo supera
        try:
            with automatic():
                app = quick_apply(session, profile, match.job_id, user_email="Da solo")  # confirmed=False: anteprima
        except Exception:  # noqa: BLE001 - l'errore resta su quell'annuncio, gli altri vanno avanti
            session.rollback()
            log.exception("Da solo: annuncio saltato per un errore")
            continue
        session.add(ApplicationEvent(application_id=app.id, kind=EVENT))
        session.commit()
        room -= 1
        prepared.append(app)
    ready = [a for a in prepared if a.status == "anteprima"]
    if ready:
        notify(session, profile.id, "candidature_pronte", f"{len(ready)} candidature pronte da controllare",
               "Nulla è partito: apri ognuna e premi «Conferma» se va bene.", link="/candidature")
    return prepared


def run_prepare(payload: dict[str, Any]) -> dict[str, Any]:
    from searchjob.core.db import engine

    with Session(engine) as session:
        profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
        if profile is None:
            return {"saltata": "profilo eliminato"}
        return {"preparate": len(prepare_due(session, profile)), "ora": datetime.now(UTC).isoformat()}


def schedule(profile_id: Any) -> None:
    """Dopo una ricerca riuscita: se «Da solo» è acceso, si accoda la preparazione."""
    if tasks.is_registered("autoapply.prepare"):
        tasks.submit("autoapply.prepare", {"profile_id": str(profile_id)})


tasks.register("autoapply.prepare", run_prepare)
