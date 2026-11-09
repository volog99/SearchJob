"""Iscrizione alle categorie protette (L. 68/99): dato sensibile, cifrato nella cassaforte come i documenti
d'identità. Non sta nella scheda personale, quindi non entra mai nei payload AI, nei CV o nelle lettere."""

import uuid
from typing import Literal

from searchjob.core.vault import VaultLocked, vault

Category = Literal["art1", "art18", "non_indicato"]


def _name(profile_id: uuid.UUID) -> str:
    return f"l68:{profile_id}"


def get_category(profile_id: uuid.UUID) -> str | None:
    """None se il dato manca o la cassaforte è chiusa: nessun bonus, nessun errore."""
    try:
        return vault.get_secret(_name(profile_id))
    except VaultLocked:
        return None


def set_category(profile_id: uuid.UUID, value: Category | None) -> None:
    """Richiede la cassaforte aperta (VaultLocked altrimenti). None cancella il dato."""
    if value is None:
        vault.delete_secret(_name(profile_id))
    else:
        vault.key()  # solleva VaultLocked prima di scrivere
        vault.put_secret(_name(profile_id), value)
