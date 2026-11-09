import uuid
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, select

from searchjob.notifications.models import Notification

DEDUP = timedelta(hours=24)


def notify(session: Session, profile_id: uuid.UUID, kind: str, title: str, body: str | None = None,
           link: str | None = None) -> Notification:
    """Una notifica; la stessa (tipo + link + titolo) nelle ultime 24 ore non si ripete."""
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
    return note
