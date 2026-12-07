"""Interfaccia pubblica del profilo: scheda (`sheet`) e preferenze. Gli altri moduli importano da qui."""

from typing import Any

from searchjob.privacy import Consent
from searchjob.profiles.answers import (
    AUTO_SOURCES,
    AnswerSource,
    Missing,
    Resolved,
    confirm_alias,
    resolve,
    suggest_alias,
    usable_in_auto,
)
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


def pending_proposals(session: Any, profile_id: Any) -> int:
    """Quanti fatti letti dai documenti aspettano la conferma dell'utente (per il centro «Avvisi»)."""
    from sqlmodel import select

    from searchjob.profiles.proposals import Proposal

    return len(session.exec(select(Proposal.id).where(Proposal.profile_id == profile_id,
                                                      Proposal.status == "in_attesa")).all())


__all__ = ["AUTO_SOURCES", "AnswerSource", "Missing", "Patch", "Preferences", "Resolved", "Sheet", "Skill", "Source",
           "Support", "analyze_confirmed", "confirm_alias", "normalize_name", "pending_proposals", "resolve", "split_name", "suggest_alias",
           "usable_in_auto"]
