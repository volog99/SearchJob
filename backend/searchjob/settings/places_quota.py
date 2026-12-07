"""Quota mensile di Google Places: un solo contatore (`places_usage` nelle impostazioni) per l'indagine online e per
le aziende spontanee, così i due moduli non superano insieme il limite gratuito. Interfaccia: `take`."""

import threading
from datetime import UTC, datetime

from sqlmodel import Session

from searchjob.core import keys
from searchjob.settings.service import get_settings, update_settings

_lock = threading.Lock()  # lettura e scrittura del conteggio sono un passo solo


def this_month() -> str:
    return datetime.now(UTC).strftime("%Y-%m")


def take(key_id: str | None = None) -> bool:
    """Conta una richiesta prima che parta; `False` se la quota del mese è finita (nessuna richiesta)."""
    from searchjob.core import db

    month = this_month()
    with _lock, Session(db.engine) as session:
        cfg = get_settings(session)
        usage = cfg.places_usage or {}
        used = int(usage.get("richieste", 0)) if usage.get("mese") == month else 0
        if used >= cfg.places_monthly_cap:
            return False
        update_settings(session, {"places_usage": {"mese": month, "richieste": used + 1}}, log=False)
    keys.record_use(key_id, 1)
    return True
