"""Etichette di età e di annuncio fantasma (T8) aggiornate senza scrivere nelle rotte GET (regole 68 e 110).

L'elenco degli annunci le ricalcola su copie a ogni lettura (cambiano col passare dei giorni, quindi l'utente le vede
sempre giuste); il job periodico e la fine di ogni ricerca le salvano, così anche le altre viste che leggono il
punteggio salvato (cruscotto, riepilogo, esportazione, assistente) restano allineate."""

import logging
import time
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlmodel import Session, select

from searchjob.core import tasks
from searchjob.jobs.models import Job, JobMatch
from searchjob.jobs.staleness import refresh_labels, same_text_cities
from searchjob.settings.service import read_settings

EVERY = 3600.0  # secondi tra un salvataggio periodico e l'altro
_last_poll = 0.0


def _refresh(session: Session, jobs: Sequence[Job], matches: dict[uuid.UUID, JobMatch],
             now: datetime) -> list[JobMatch]:
    cfg = read_settings(session)
    cities = same_text_cities([j.data or {} for j in jobs])  # stesso testo in più città, su tutti gli annunci
    return [m for j, n in zip(jobs, cities, strict=True)
            if (m := matches.get(j.id)) is not None
            and refresh_labels(m, j.data or {}, now, cfg, active=j.active, source=j.source, cities=n)]


def fresh_matches(session: Session, jobs: Sequence[Job], now: datetime | None = None) -> dict[uuid.UUID, JobMatch]:
    """Valutazioni con le etichette ricalcolate, su copie staccate dalla sessione: il database non cambia."""
    copies = {j.id: JobMatch.model_validate(m.model_dump()) for j in jobs if (m := session.get(JobMatch, j.id))}
    _refresh(session, jobs, copies, now or datetime.now(UTC))
    return copies


def save_fresh_labels(session: Session, profile_id: uuid.UUID, now: datetime | None = None) -> int:
    """Salva le etichette ricalcolate degli annunci del profilo; restituisce quante valutazioni sono cambiate.
    Le valutazioni si rileggono dal database (niente copie vecchie della sessione di una ricerca lunga): un punteggio
    riscritto dal worker in quei millisecondi tra lettura e commit resta l'unico caso non coperto."""
    session.expire_all()
    jobs =session.exec(select(Job).where(Job.profile_id == profile_id, Job.source != "spontanea")).all()
    stored = {j.id: m for j in jobs if (m := session.get(JobMatch, j.id))}
    changed = _refresh(session, jobs, stored, now or datetime.now(UTC))
    if changed:
        session.add_all(changed)
        session.commit()
    return len(changed)


def poll() -> None:
    """Dal worker, una volta all'ora: le etichette salvate seguono il passare dei giorni."""
    global _last_poll
    if _last_poll and time.monotonic() - _last_poll < EVERY:
        return
    _last_poll = time.monotonic()
    from searchjob.core.db import engine
    from searchjob.profiles.models import Profile

    with Session(engine) as session:
        for profile_id in session.exec(select(Profile.id)).all():
            try:
                save_fresh_labels(session, profile_id)
            except Exception:  # noqa: BLE001 - un profilo che non riesce non ferma gli altri
                session.rollback()
                logging.getLogger("searchjob").exception("Etichette degli annunci non salvate per un profilo")


tasks.register_periodic(poll)
