"""Lettera di presentazione (Copywriter) e risposte ai form: solo fatti della scheda e della banca risposte."""

import re
from typing import Any

from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.cv.fidelity import FidelityError, check_fidelity
from searchjob.jobs.models import JobPosting
from searchjob.profiles.answers import add_pending_question, find_answer
from searchjob.profiles.sheet import Sheet

_LEFTOVER = re.compile(r"\s*<[A-Z]+_\d+>")


def write_letter(session: Session, profile: Any, job: JobPosting) -> list[str]:
    sheet = Sheet.model_validate(profile.sheet or {})
    result = run_role("copywriter", {"profilo": sheet.model_dump(mode="json", exclude_none=True),
                                     "annuncio": job.model_dump(exclude_none=True)},
                      profile_id=profile.id, session=session)
    paragraphs = [_LEFTOVER.sub("", p).strip() for p in result.get("paragraphs", [])]
    paragraphs = [p for p in paragraphs if p]
    violations = check_fidelity(sheet, "\n".join(paragraphs))
    if violations:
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
