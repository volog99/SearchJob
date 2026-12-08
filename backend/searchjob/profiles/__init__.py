"""Interfaccia pubblica del profilo: scheda (`sheet`) e preferenze. Gli altri moduli importano da qui."""

from typing import Any

from searchjob.privacy import Consent
from searchjob.profiles.answers import (
    AUTO_SOURCES,
    RESERVED,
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


def answer_origin(session: Any, profile_id: Any, answer_id: str) -> str | None:
    """Chi ha scritto la risposta della banca `answer_id` di questo profilo: `utente` (il capo), `scheda`
    (`seed_from_sheet`, da più voci della scheda); `None` per un id che non c'è o di un altro profilo. `answer_id` è
    l'id o il `ref` di `resolve` (`answer:<id>`); un alias (`alias:<id>`) o altro non vale: si verifica come la lettera."""
    import uuid

    from searchjob.profiles.answers import Answer

    try:
        answer = session.get(Answer, uuid.UUID(answer_id.removeprefix("answer:")))
    except ValueError:
        return None
    return answer.origin if answer is not None and answer.profile_id == profile_id else None


def written_by_user(session: Any, profile_id: Any, answer_id: str) -> bool:
    """La risposta della banca `answer_id` l'ha scritta il capo (`origin="utente"`) in questo profilo. Un id che non
    c'è, di un altro profilo o di una risposta nata dalla scheda o dall'AI: `False` (si verifica come la lettera)."""
    return answer_origin(session, profile_id, answer_id) == "utente"


__all__ = ["AUTO_SOURCES", "RESERVED", "AnswerSource", "Missing", "Patch", "Preferences", "Resolved", "Sheet", "Skill", "Source",
           "Support", "analyze_confirmed", "answer_origin", "confirm_alias", "normalize_name", "pending_proposals",
           "resolve", "split_name", "suggest_alias", "usable_in_auto", "written_by_user"]
