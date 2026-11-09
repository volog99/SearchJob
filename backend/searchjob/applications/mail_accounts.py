"""Account email per l'invio delle candidature: un solo elenco, due ingressi (Candidature e Connettori)."""

import uuid
from typing import Any

from sqlmodel import Session

from searchjob.applications.models import MailAccount
from searchjob.core.vault import vault


class AccountTaken(Exception):
    """L'indirizzo è già configurato da un altro utente."""


def save_account(session: Session, owner_id: uuid.UUID, data: dict[str, Any], password: str) -> MailAccount:
    """Salva l'account con la password nella cassaforte (VaultLocked se è chiusa)."""
    address = str(data["address"])
    current = session.get(MailAccount, address)
    if current and current.owner_id not in (None, owner_id):
        raise AccountTaken(address)
    vault.put_secret(f"smtp:{address}", password)
    account = MailAccount(**{**data, "address": address}, owner_id=owner_id)
    session.merge(account)
    session.commit()
    return account
