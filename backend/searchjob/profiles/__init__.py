"""Interfaccia pubblica del profilo: scheda (`sheet`) e preferenze. Gli altri moduli importano da qui."""

from typing import Any

from searchjob.privacy import Consent
from searchjob.profiles.preferences import Preferences, Support
from searchjob.profiles.sheet import (
    Patch,
    Sheet,
    Skill,
    Source,
    normalize_name,
    split_name,
)


def analyze_confirmed(document_id: str, consents: tuple[Consent, ...]) -> dict[str, Any]:
    """Analisi di un documento subito dopo la lettura con la conferma dell'utente (stesso giro: il gettone non si
    salva). Import qui dentro: chi importa `searchjob.profiles` non carica l'AI."""
    from searchjob.profiles.proposals import run_analyze

    return run_analyze({"document_id": document_id}, consents=consents)


__all__ = ["Patch", "Preferences", "Sheet", "Skill", "Source", "Support", "analyze_confirmed", "normalize_name",
           "split_name"]
