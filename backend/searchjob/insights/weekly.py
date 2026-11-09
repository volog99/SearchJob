"""Commento settimanale dell'Assistente sui risultati (spec Analisi dei risultati §6).

Solo numeri aggregati per gruppo ed esperimenti: niente nomi di aziende, testi o dati personali (passa
comunque da `run_role`, quindi da `pseudonymize()`). Una chiamata a settimana, dal riepilogo; senza
provider o con il commento spento non si scrive nulla. Le osservazioni non generano proposte."""

from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session

from searchjob.ai.runner import AllModelsFailed, run_role
from searchjob.insights.experiments import active_experiment, counts
from searchjob.insights.metrics import group_rates
from searchjob.settings.service import get_settings

GROUPS = ("fonte", "canale", "punteggio", "tipo", "eta_annuncio")


def _payload(session: Session, profile: Any) -> dict[str, Any]:
    now = datetime.now(UTC)
    groups = {by: [{"gruppo": r.key, "n": r.n, "risposta": r.any_rate, "positiva": r.positive_rate,
                    "colloquio": r.interview_rate} for r in group_rates(session, profile, by, None, now=now)]
              for by in GROUPS}
    exp = active_experiment(session)
    experiments = []
    if exp is not None:
        c = counts(session, profile, exp.key, now)
        experiments.append({"esperimento": exp.nome, "A": {"positive": c["A"][0], "n": c["A"][1]},
                            "B": {"positive": c["B"][0], "n": c["B"][1]}})
    return {"compito": "risultati", "gruppi": groups, "esperimenti": experiments}


def weekly_comment(session: Session, profile: Any) -> list[str] | None:
    if not get_settings(session).ai_weekly_comment:
        return None
    payload = _payload(session, profile)
    if not any(payload["gruppi"].values()):
        return None
    try:
        out = run_role("assistente", payload, profile_id=profile.id, session=session, skills=["risultati"])
    except AllModelsFailed:
        return None
    lines = [line.strip().lstrip("-•").strip() for line in str(out.get("risposta") or "").splitlines()]
    return [line for line in lines if line][:3] or None
