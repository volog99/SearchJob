"""Errori di fila di una fonte: avviso e spegnimento secondo le soglie di Impostazioni → Fonti."""

import uuid

from sqlmodel import Session

from searchjob.jobs.models import OFF_FROM, Source
from searchjob.notifications.service import notify
from searchjob.settings.service import get_settings

STREAK = "errori_di_fila"  # interno: si azzera quando la fonte va a buon fine o l'utente la riaccende


def record(session: Session, profile_id: uuid.UUID, source: Source) -> None:
    """Da chiamare dopo ogni lettura: conta gli errori di fila, avvisa e, se richiesto, spegne la fonte."""
    streak = int(source.config.get(STREAK, 0))
    if source.status != "errore":
        if streak:
            source.config = {k: v for k, v in source.config.items() if k != STREAK}
            session.add(source)
            session.commit()
        return
    streak += 1
    source.config = {**source.config, STREAK: streak}
    cfg = get_settings(session)
    name = source.name or source.kind
    if cfg.source_notify_after and streak == cfg.source_notify_after:
        notify(session, profile_id, "fonte_non_risponde", f"Una fonte non risponde: {name}",
               f"Nessuna risposta per {streak} letture di fila. {source.last_error or ''}".strip(),
               link="/settings/ricerca")
    if cfg.source_off_after and streak >= cfg.source_off_after:
        source.config = {**source.config, OFF_FROM: {"status": source.status, "last_error": source.last_error}}
        source.status = "disattiva"
        notify(session, profile_id, "fonte_non_risponde", f"Fonte spenta: {name}",
               f"Spenta dopo {streak} errori di fila: la riaccendi tu, in Fonti.", link="/settings/ricerca")
    session.add(source)
    session.commit()
