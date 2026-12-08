"""Affinità in locale (spec 2026-11-11 §5.2): vettori calcolati sul PC, nessun testo verso l'esterno."""

from typing import Any


def title_similarity(title: str, others: tuple[str, ...]) -> float | None:
    """Quanto il titolo somiglia al più vicino degli altri testi (0-1); `None` senza modello locale o testi."""
    from searchjob.affinity import model

    if not others or not model.available():
        return None
    vectors = model.encode([title, *others])
    return float(max(0.0, min(1.0, (vectors[1:] @ vectors[0]).max())))


def prepare_skills(session: Any, profile: Any) -> Any:
    """Competenze richieste e mancanti del profilo; se non sono pronte le mette in preparazione."""
    from searchjob.affinity import skills

    return skills.prepare(session, profile)


def run_prepare_skills(payload: dict[str, Any]) -> dict[str, Any]:
    from searchjob.affinity import skills

    return skills.run_prepare(payload)
