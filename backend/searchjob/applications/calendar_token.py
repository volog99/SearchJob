"""Token del feed ICS, uno per profilo (spec funzioni prima del collaudo §2.6).

Il token è lungo e casuale (256 bit) e fa da sola chiave della rotta senza accesso: nel database c'è solo la sua
impronta sha256, quindi non si rilegge; «Rigenera» ne crea uno nuovo e il vecchio smette di funzionare."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime

from sqlmodel import Session, select

from searchjob.models import User
from searchjob.profiles.models import CalendarToken, Profile


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue(session: Session, profile_id: uuid.UUID) -> str:
    """Token nuovo per il profilo (sostituisce il precedente); si restituisce in chiaro una volta sola."""
    token = secrets.token_urlsafe(32)
    row = session.get(CalendarToken, profile_id)
    if row is None:
        row = CalendarToken(profile_id=profile_id, token_hash=_digest(token))
    else:
        row.token_hash, row.created_at = _digest(token), datetime.now(UTC)
    session.add(row)
    session.commit()
    return token


def revoke(session: Session, profile_id: uuid.UUID) -> None:
    row = session.get(CalendarToken, profile_id)
    if row is not None:
        session.delete(row)
        session.commit()


def active(session: Session, profile_id: uuid.UUID) -> bool:
    return session.get(CalendarToken, profile_id) is not None


def profile_for(session: Session, token: str) -> Profile | None:
    """Il profilo del token, solo se il proprietario è attivo; altrimenti nessuno (la rotta risponde 404)."""
    if not token or len(token) > 100:
        return None
    row = session.exec(select(CalendarToken).where(CalendarToken.token_hash == _digest(token))).first()
    profile = session.get(Profile, row.profile_id) if row else None
    owner = session.get(User, profile.owner_id) if profile else None
    return profile if owner is not None and owner.is_active else None
