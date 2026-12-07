"""Lettera di presentazione (Copywriter) e risposte ai form: solo fatti della scheda e della banca risposte."""

import re
from typing import Any

from sqlmodel import Session

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.runner import run_role
from searchjob.cv import FidelityError, check_fidelity
from searchjob.jobs.clean import posting_for_ai
from searchjob.jobs.models import JobPosting
from searchjob.profiles import Sheet
from searchjob.profiles.answers import add_pending_question, find_answer

_LEFTOVER = re.compile(r"\s*<[A-Z]+_\d+>")


def write_letter(session: Session, profile: Any, job: JobPosting, variante: str | None = None, *,
                 fixes: list[str] | None = None) -> list[str]:
    """`variante` (esperimento «lettera»): «breve» o «lunga», spiegate nel system prompt del Copywriter.
    `fixes`: le debolezze trovate dal Selezionatore, da correggere riscrivendo (spec dell'invio §4.7)."""
    sheet = Sheet.model_validate(profile.sheet or {})
    payload: dict[str, Any] = {"profilo": sheet.model_dump(mode="json", exclude_none=True),
                               "annuncio": posting_for_ai(job)}
    if variante:
        payload["variante"] = variante
    if fixes:
        payload["da_correggere"] = fixes
    result = run_role("copywriter", payload,
                      profile_id=profile.id, session=session)
    paragraphs = [_LEFTOVER.sub("", p).strip() for p in result.get("paragraphs", [])]
    paragraphs = [p for p in paragraphs if p]
    violations = check_fidelity(sheet, "\n".join(paragraphs))
    if violations:
        agent_errors.record(session, "copywriter", "bozza_non_fedele", "Lettera: " + agent_errors.describe(violations),
                            profile_id=profile.id)
        raise FidelityError(violations)
    return paragraphs


def answer_questions(session: Session, profile: Any, questions: list[str]) -> tuple[dict[str, str], list[str]]:
    """Le risposte arrivano solo dalla banca: una domanda sconosciuta diventa «da rispondere», mai inventata."""
    found, missing = {}, []
    for q in questions:
        answer = find_answer(session, profile.id, q)
        if answer:
            found[q] = answer.answer
        else:
            missing.append(q)
            add_pending_question(session, profile.id, q)
    return found, missing
