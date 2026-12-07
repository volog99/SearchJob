"""Lettera di presentazione (Copywriter) e risposte ai form: solo fatti della scheda e della banca risposte."""

import hashlib
import re
from typing import Any

from sqlmodel import Session

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.runner import run_role
from searchjob.cv import (
    FidelityError,
    check_fidelity,
    facts_beyond,
    provenance,
    sentences,
    unsupported,
)
from searchjob.jobs.clean import clean_text, posting_for_ai
from searchjob.jobs.models import JobPosting
from searchjob.privacy.destination import Data
from searchjob.profiles import Missing, Resolved, Sheet
from searchjob.profiles.answers import add_pending_question, find_answer

_LEFTOVER = re.compile(r"\s*<[A-Z]+_\d+>")
# Solo la motivazione, riconosciuta in positivo: «perché hai lasciato il lavoro?» chiede un fatto che non abbiamo
_MOTIVATION = re.compile(
    r"perch[eé] (vuoi|vorresti|ti (candidi|interess|piace)|(la )?nostra|proprio noi|(questa|questo) "
    r"(azienda|posizione|ruolo|lavoro|offerta|opportunit))|\bmotivazion|cosa ti (attira|spinge|motiva|interessa)|"
    r"why (do you want|are you (applying|interested)|us\b|this (role|company|position))|what (attracts|motivates) you",
    re.I)
OPEN_SENTENCES = 3


def open_answer(session: Session, profile: Any, question: str, letter: list[str]) -> Resolved | Missing:
    """Risposta aperta di motivazione (§4.5 punto 4): 2–3 frasi con i soli fatti della lettera già verificata, che
    superano la fedeltà. Ogni altro caso è `Missing` e passa al capo."""
    missing = Missing(question=question)
    sheet = Sheet.model_validate(profile.sheet or {})
    text = "\n".join(letter).strip()
    if not (text and _MOTIVATION.search(question)) or check_fidelity(sheet, text) \
            or unsupported(provenance(sheet, text)):
        return missing
    result = run_role("copywriter",
                      {"compito": "risposta_aperta", "domanda": clean_text(question)[0], "lettera": letter},
                      profile_id=profile.id, session=session, skills=["risposta_aperta"], data=Data.PERSONAL_TEXT)
    parts = [p for raw in result.get("paragraphs", []) if (p := _LEFTOVER.sub("", raw).strip())]
    answer = " ".join(parts)
    if not parts or len(sentences(answer)) > OPEN_SENTENCES:
        return missing
    violations = check_fidelity(sheet, answer)
    if violations or unsupported(provenance(sheet, answer)) or facts_beyond(sheet, answer, text):
        why = agent_errors.describe(violations) if violations else "contiene fatti che non sono nella lettera"
        agent_errors.record(session, "copywriter", "bozza_non_fedele", f"Risposta aperta: {why}",
                            profile_id=profile.id)
        return missing
    return Resolved(answer, "lettera", f"lettera:{hashlib.sha256(text.encode()).hexdigest()[:16]}")


def write_letter(session: Session, profile: Any, job: JobPosting, variante: str | None = None) -> list[str]:
    """`variante` (esperimento «lettera»): «breve» o «lunga», spiegate nel system prompt del Copywriter."""
    sheet = Sheet.model_validate(profile.sheet or {})
    payload = {"profilo": sheet.model_dump(mode="json", exclude_none=True), "annuncio": posting_for_ai(job)}
    if variante:
        payload["variante"] = variante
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
