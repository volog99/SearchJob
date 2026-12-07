import uuid

from fastapi import APIRouter, HTTPException
from sqlmodel import col, select, update

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.applications import sfl as _sfl  # noqa: F401  (registra il promemoria SFL)
from searchjob.applications import summary as _summary  # noqa: F401  (registra il riepilogo settimanale)
from searchjob.notifications import reminders as _reminders  # noqa: F401  (registra i promemoria di colloqui e scadenze)
from searchjob.notifications.models import Notification
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["notifications"])


@router.get("/profiles/{profile_id}/notifications", response_model=list[Notification])
def list_notifications(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                       unread: bool = False) -> list[Notification]:
    profile = get_owned_profile(session, user, profile_id)
    q = select(Notification).where(Notification.profile_id == profile.id)
    if unread:
        q = q.where(Notification.read == False)  # noqa: E712
    return list(session.exec(q.order_by(col(Notification.created_at).desc()).limit(100)).all())


@router.post("/notifications/{notification_id}/read", response_model=Notification)
def mark_read(notification_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Notification:
    note = session.get(Notification, notification_id)
    if note is None:
        raise HTTPException(404, "Notifica non trovata")
    get_owned_profile(session, user, note.profile_id)
    note.read = True
    session.add(note)
    session.commit()
    session.refresh(note)
    return note


@router.post("/profiles/{profile_id}/notifications/read-all")
def mark_all_read(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> dict[str, int]:
    profile = get_owned_profile(session, user, profile_id)
    result = session.execute(update(Notification).where(Notification.profile_id == profile.id,
                                                        Notification.read == False).values(read=True))  # noqa: E712
    session.commit()
    return {"letti": result.rowcount}  # type: ignore[attr-defined]
