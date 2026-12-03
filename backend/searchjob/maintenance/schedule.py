"""Manutenzione mensile dal worker: controllo e compattazione, poi un avviso in app.

Non cancella mai nulla: con un problema avvisa e propone il ripristino, altrimenti propone la pulizia se c'è
qualcosa da liberare. Le due azioni si fanno solo da Impostazioni → Sistema → Manutenzione, con conferma.
"""

import logging
import time
from datetime import UTC, datetime

from sqlmodel import Session, col, select

from searchjob.maintenance import service
from searchjob.maintenance.cleanup import preview_cleanup
from searchjob.models import User
from searchjob.notifications.service import notify
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings

log = logging.getLogger(__name__)
LINK = "/settings/sistema"
FIRST_DELAY = 600.0  # secondi dopo l'avvio: l'avvio resta leggero
EVERY_POLL = 3600.0
_started = time.monotonic()
_last_poll = 0.0


def _admin_profiles(session: Session) -> list[Profile]:
    query = select(Profile).join(User, col(User.id) == Profile.owner_id).where(col(User.is_superuser).is_(True))
    return list(session.exec(query))


def _mb(n: int) -> str:
    return f"{n / 1_048_576:.1f}".replace(".", ",")


def _propose(session: Session, loc: service.Locations, state: service.State, now: datetime) -> None:
    profiles = _admin_profiles(session)
    if state.problem:
        for p in profiles:
            notify(session, p.id, "manutenzione", "Problema nel database",
                   "Il controllo mensile ha trovato un errore. Puoi ripristinare l'ultimo backup buono.", LINK)
        return
    months = get_settings(session).cleanup_months
    if not months or not profiles:
        return
    report = preview_cleanup(session, loc, months, now)
    if report.jobs or report.files:
        body = (f"{report.jobs} annunci vecchi e {report.files} file non più usati, circa {_mb(report.bytes)} MB. "
                "Si cancellano solo se confermi.")
        for p in profiles:
            notify(session, p.id, "manutenzione", "Puoi liberare spazio", body, LINK)


def run_if_due(now: datetime) -> service.State | None:
    """Una volta al mese; None se non è il momento o se un'altra manutenzione è in corso."""
    loc = service.locations()
    if not service.is_due(loc, now):
        return None
    try:
        state = service.check_and_compact(loc, now)
    except service.MaintenanceBusy:
        return None
    from searchjob.core.db import engine

    try:
        with Session(engine) as session:
            _propose(session, loc, state, now)
    except Exception:  # il database rotto non deve fermare il worker
        log.exception("Avviso della manutenzione non riuscito")
    return state


def poll_monthly() -> None:
    """Dal worker ogni minuto: la prima volta dopo 10 minuti, poi al massimo una volta all'ora."""
    global _last_poll
    now = time.monotonic()
    if now - _started < FIRST_DELAY or (_last_poll and now - _last_poll < EVERY_POLL):
        return
    _last_poll = now
    run_if_due(datetime.now(UTC))


def _register() -> None:
    from searchjob.core import tasks
    from searchjob.core.config import settings

    if settings.SCHEDULE_SEARCH:
        tasks.register_periodic(poll_monthly)


_register()
