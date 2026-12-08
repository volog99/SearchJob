"""Tempo attivo del capo su una candidatura (spec funzioni prima del collaudo §2.9, scelta 5a).

La pagina conta i secondi attivi e li manda all'uscita: qui si sommano in `Application.capo_seconds`, con un tetto per
richiesta e uno al giorno. Il contatore del giorno sta in un evento interno (`EVENT`, uno per giorno italiano), che si
cancella con la candidatura e non compare nella cronologia. È una stima per difetto: ciò che il capo fa fuori
dall'app non si misura."""

import threading
from datetime import UTC, datetime

from sqlmodel import Session, col, select, update

from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core.itdates import ROME

EVENT = "tempo_attivo"
MAX_PER_REQUEST = 2 * 3600
MAX_PER_DAY = 8 * 3600
_lock = threading.Lock()  # due schede che chiudono insieme non devono superare il tetto del giorno


def add(session: Session, app: Application, seconds: int, *, now: datetime | None = None) -> int:
    """Somma i secondi (tagliati ai due tetti) e restituisce quanti ne ha contati."""
    now = now or datetime.now(UTC)
    today = now.astimezone(ROME).date()
    with _lock:
        last = session.exec(select(ApplicationEvent)
                            .where(ApplicationEvent.application_id == app.id, ApplicationEvent.kind == EVENT)
                            .order_by(col(ApplicationEvent.created_at).desc())).first()
        if last is not None:
            day = last.created_at if last.created_at.tzinfo else last.created_at.replace(tzinfo=UTC)
            if day.astimezone(ROME).date() != today:
                last = None
        done = int(last.detail or 0) if last else 0
        counted = max(0, min(seconds, MAX_PER_REQUEST, MAX_PER_DAY - done))
        if counted:
            row = last or ApplicationEvent(application_id=app.id, kind=EVENT, created_at=now)
            row.detail = str(done + counted)
            session.add(row)
            # somma nel database, mai su un valore letto prima
            session.exec(update(Application).where(col(Application.id) == app.id)
                         .values(capo_seconds=col(Application.capo_seconds) + counted))
            session.commit()
            session.refresh(app)
    return counted
