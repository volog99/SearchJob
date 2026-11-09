from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from searchjob.settings.models import AppSettings


def get_settings(session: Session) -> AppSettings:
    """Impostazioni correnti; la riga si crea con i predefiniti alla prima lettura."""
    current = session.get(AppSettings, 1)
    if current is None:
        session.add(AppSettings(id=1))
        try:
            session.commit()
        except IntegrityError:  # creata nel frattempo da un'altra richiesta
            session.rollback()
        current = session.get(AppSettings, 1)
    assert current is not None
    return current


def update_settings(session: Session, changes: dict[str, Any]) -> AppSettings:
    """Aggiorna solo i campi inviati; `None` riporta un campo al suo predefinito."""
    current = get_settings(session)
    defaults = AppSettings()
    for key, value in changes.items():
        setattr(current, key, getattr(defaults, key) if value is None else value)
    session.add(current)
    session.commit()
    session.refresh(current)
    return current
