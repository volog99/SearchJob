import uuid
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from searchjob.notifications import system
from searchjob.notifications.models import Notification
from searchjob.settings.service import get_settings

DEDUP = timedelta(hours=24)
SYSTEM_BODY = "Dettagli in SearchJob, negli «Avvisi» in alto."


def notify(session: Session, profile_id: uuid.UUID, kind: str, title: str, body: str | None = None,
           link: str | None = None) -> Notification | None:
    """Una notifica; la stessa (tipo + link + titolo) nelle ultime 24 ore non si ripete.

    `None` se l'evento è spento in Impostazioni → Notifiche (evento assente = acceso). Una notifica nuova diventa
    anche un avviso del sistema operativo, se per quell'evento `sistema` non è spento (T5): con «in app» spento
    tacciono tutti i canali, perché sistema e browser ripetono la notifica salvata.
    """
    event = (get_settings(session).notify_events or {}).get(kind)
    if isinstance(event, dict) and event.get("app") is False:
        return None
    since = datetime.now(UTC) - DEDUP
    existing = session.exec(select(Notification).where(Notification.profile_id == profile_id, Notification.kind == kind,
                                                       Notification.link == link, Notification.title == title[:300],
                                                       Notification.created_at >= since)).first()
    if existing:
        return existing
    note = Notification(profile_id=profile_id, kind=kind, title=title[:300], body=body, link=link)
    session.add(note)
    session.commit()
    session.refresh(note)
    if not (isinstance(event, dict) and event.get("sistema") is False):
        # solo il titolo: il testo può essere un estratto di email o il riepilogo, che resta nell'app
        system.show(note.title, SYSTEM_BODY)
    return note
