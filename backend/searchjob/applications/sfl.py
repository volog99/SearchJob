"""Promemoria del Supporto Formazione e Lavoro (spec Fonti pubbliche §4).

La disponibilità va confermata su SIISL ogni 90 giorni (DL 48/2023, art. 12): il promemoria parte al
giorno 83, cioè 7 giorni prima. Campi vuoti o SFL non attivo → nessun promemoria. SIISL non si legge mai
in automatico: il promemoria porta alla pagina ufficiale."""

import time
from datetime import UTC, date, datetime, timedelta

from sqlmodel import Session, select

from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.notifications.service import notify
from searchjob.profiles.models import Profile
from searchjob.profiles.preferences import Preferences

PERIOD = 90
REMIND_AT = PERIOD - 7
SIISL_URL = "https://siisl.lavoro.gov.it"
_last_check = 0.0


def sfl_reminders(session: Session, today: date) -> int:
    sent = 0
    for profile in session.exec(select(Profile)).all():
        prefs = Preferences.model_validate(profile.preferences or {})
        if not prefs.sfl_attivo or prefs.sfl_ultima_conferma is None:
            continue
        if (today - prefs.sfl_ultima_conferma).days < REMIND_AT:
            continue
        deadline = prefs.sfl_ultima_conferma + timedelta(days=PERIOD)
        late = "scaduta il" if today > deadline else "entro il"
        title = f"Conferma su SIISL la partecipazione al Supporto Formazione e Lavoro {late} {deadline:%d/%m/%Y}"
        if notify(session, profile.id, "sfl", title, "Poi aggiorna qui la data dell'ultima conferma.",
                  link=SIISL_URL):
            sent += 1
    return sent


def poll_sfl() -> None:
    """Una volta all'ora basta: la notifica uguale non si ripete nelle 24 ore."""
    global _last_check
    if time.monotonic() - _last_check < 3600:
        return
    _last_check = time.monotonic()
    with Session(engine) as session:
        sfl_reminders(session, datetime.now(UTC).date())


if settings.SCHEDULE_SEARCH:
    tasks.register_periodic(poll_sfl)
