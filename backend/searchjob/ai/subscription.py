"""Provider di tipo «abbonamento» (spec §4.1; termini in docs/riuso/2026-11-10-termini-abbonamento.md).

Uso personale: lo attiva solo l'amministratore, che resta il solo utente a poterlo usare. Per gli altri utenti
dell'istanza il collegamento non compare e il router non lo sceglie mai.
"""

import uuid

from sqlmodel import Session

from searchjob.ai.models import ProviderConnection
from searchjob.ai.providers.base import Provider, ProviderError
from searchjob.ai.providers.claude_cli import NAME as CLAUDE
from searchjob.ai.providers.claude_cli import ClaudeCliProvider
from searchjob.catalog.files import load_yaml

KIND = "abbonamento"
UNAVAILABLE = "Non disponibile: termini d'uso incerti"


def _meta(provider: str) -> dict:
    return load_yaml("providers.yaml").get(provider) or {}


def is_subscription(conn: ProviderConnection) -> bool:
    """Dal tipo salvato o dal catalogo: un tipo sbagliato nel corpo della richiesta non aggira il controllo."""
    return conn.kind == KIND or _meta(conn.provider).get("tipo") == KIND


def allowed(conn: ProviderConnection, user_id: uuid.UUID | None) -> bool:
    return not is_subscription(conn) or (user_id is not None and conn.owner_id == user_id)


def claim(conn: ProviderConnection, user_id: uuid.UUID) -> None:
    """Collegamento nuovo: un abbonamento senza adattatore si rifiuta; uno valido è dell'admin che lo attiva."""
    if not is_subscription(conn):
        return
    meta = _meta(conn.provider)
    if meta.get("tipo") != KIND or meta.get("disponibile") is False:
        raise ValueError(UNAVAILABLE)
    conn.kind, conn.owner_id, conn.base_url = KIND, user_id, None


def provider_for(conn: ProviderConnection) -> Provider:
    if conn.provider == CLAUDE:
        return ClaudeCliProvider()
    raise ProviderError("unavailable", UNAVAILABLE)


def profile_owner(session: Session, profile_id: uuid.UUID) -> uuid.UUID | None:
    from searchjob.profiles.models import Profile

    profile = session.get(Profile, profile_id)
    return profile.owner_id if profile else None
