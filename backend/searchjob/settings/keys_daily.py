"""Controllo giornaliero gratuito delle chiavi salvate (spec Verifica chiavi §6).

Solo servizi che non costano nulla: OpenRouter (elenco e credito), Ollama e LM Studio (locali), Reddit.
Anthropic, OpenAI, Gemini (una richiesta a pagamento) e Tavily (`/usage` forse a consumo) restano alla verifica
manuale e all'uso reale. Con la cassaforte chiusa non si controlla nulla."""

import time
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, col, select

from searchjob.ai import keycheck as ai_keycheck
from searchjob.ai import subscription
from searchjob.ai.models import ProviderConnection
from searchjob.core import keys
from searchjob.core.keys_models import KeyStatus, ServiceKey
from searchjob.core.vault import VaultLocked, vault
from searchjob.jobs import keycheck as svc_keycheck
from searchjob.settings.keys import save_check

FREE_AI = ("openrouter", "ollama", "lmstudio")
FREE_SERVICES = ("reddit",)
EVERY = timedelta(hours=24)
_last_poll = 0.0


def _due(session: Session, key_ref: object, now: datetime) -> bool:
    st = session.get(KeyStatus, str(key_ref))
    if st is None or st.checked_at is None:
        return True
    checked = st.checked_at if st.checked_at.tzinfo else st.checked_at.replace(tzinfo=UTC)
    return now - checked >= EVERY


def daily_check(session: Session, now: datetime | None = None) -> int:
    """Verifica le chiavi gratuite non controllate nelle ultime 24 ore; restituisce quante ne ha verificate."""
    now = now or datetime.now(UTC)
    done = 0
    try:
        for conn in session.exec(select(ProviderConnection).where(col(ProviderConnection.provider).in_(FREE_AI))):
            if subscription.is_subscription(conn) or not _due(session, conn.id, now):
                continue
            secret = vault.get_secret(conn.secret_name) if conn.secret_name else None
            try:
                save_check(session, conn.id, ai_keycheck.check_ai(conn, secret), now)
            except Exception:  # noqa: BLE001 - una chiave con problemi non ferma il controllo delle altre
                session.rollback()
                continue
            done += 1
        for key in session.exec(select(ServiceKey).where(col(ServiceKey.service).in_(FREE_SERVICES))):
            if _due(session, key.id, now):
                try:
                    save_check(session, key.id, svc_keycheck.check_service(key.service, keys.key_values(key)), now)
                except VaultLocked:
                    raise
                except Exception:  # noqa: BLE001 - come sopra
                    session.rollback()
                    continue
                done += 1
    except VaultLocked:
        return done
    return done


def poll_daily_check() -> None:
    """Dal worker ogni minuto; lavora al massimo una volta all'ora (ogni chiave al massimo una volta al giorno)."""
    global _last_poll
    if _last_poll and time.monotonic() - _last_poll < 3600:
        return
    _last_poll = time.monotonic()
    from searchjob.core.db import engine

    with Session(engine) as session:
        daily_check(session)


def _register() -> None:
    from searchjob.core import tasks
    from searchjob.core.config import settings

    if settings.SCHEDULE_SEARCH:
        tasks.register_periodic(poll_daily_check)


_register()
