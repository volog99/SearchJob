"""«Trova aziende» automatico ogni 30 giorni, se attivo nelle impostazioni (spec Candidature spontanee §2.1).
Nessun token: solo ricerca e deduplica. I profili senza settore o comune si saltano."""

import time
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from searchjob.companies.exclusions import save_companies
from searchjob.companies.find import MissingInput, find_companies
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings, update_settings

EVERY = timedelta(days=30)
_last_check = 0.0


def auto_find(session: Session, now: datetime) -> int:
    cfg = get_settings(session)
    last = cfg.spont_last_auto_find
    if not cfg.spont_auto_find or (last and (last if last.tzinfo else last.replace(tzinfo=UTC)) > now - EVERY):
        return 0
    found = 0
    for profile in session.exec(select(Profile)).all():
        try:
            result = find_companies(session, profile, cfg.spont_radius_km)
        except MissingInput:
            continue
        found += len(save_companies(session, profile, result.candidates))
    update_settings(session, {"spont_last_auto_find": now})
    return found


def poll_auto_find() -> None:
    global _last_check
    if time.monotonic() - _last_check < 3600:
        return
    _last_check = time.monotonic()
    with Session(engine) as session:
        auto_find(session, datetime.now(UTC))


if settings.SCHEDULE_SEARCH:
    tasks.register_periodic(poll_auto_find)
