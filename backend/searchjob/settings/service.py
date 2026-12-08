import copy
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from searchjob.settings.models import AppSettings


def get_settings(session: Session) -> AppSettings:
    """Impostazioni correnti, senza mai scrivere (regole 68 e 110): senza la riga, i predefiniti non salvati."""
    return session.get(AppSettings, 1) or AppSettings(id=1)


def ensure_settings(session: Session) -> AppSettings:
    """La riga delle impostazioni, creata se manca: solo per chi la modifica."""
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


MERGED = ("portals", "notify_events", "criteria_levels", "reliability_levels")  # dizionari: si unisce la voce inviata, mai l'intero (salvataggi in parallelo)


def _merge(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    out = dict(old or {})
    for key, value in new.items():
        both = isinstance(value, dict) and isinstance(out.get(key), dict)
        out[key] = {**out[key], **value} if both else value
    return out


def update_settings(session: Session, changes: dict[str, Any], who: str = "SearchJob", log: bool = True,
                    reason: str | None = None) -> AppSettings:
    """Aggiorna solo i campi inviati; `None` riporta un campo al suo predefinito. I dizionari si uniscono.
    Ogni voce cambiata va nel registro delle modifiche (F51)."""
    current = ensure_settings(session)
    defaults = AppSettings()
    before = {key: copy.deepcopy(getattr(current, key)) for key in changes}
    for key, value in changes.items():
        if value is None:
            value = getattr(defaults, key)
        elif key in MERGED and isinstance(value, dict):
            value = _merge(getattr(current, key), value)
        setattr(current, key, value)
    session.add(current)
    session.commit()
    session.refresh(current)
    if log:
        from searchjob.settings.changes import record

        record(session, before, current, list(changes), who, reason)
        session.refresh(current)
    return current
