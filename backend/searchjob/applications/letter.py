"""Lettera di presentazione (Copywriter) e risposte ai form: solo fatti della scheda e della banca risposte."""

import re
from typing import Any

from sqlmodel import Session

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.runner import run_role
from searchjob.cv import Cited, FidelityError, check_fidelity, sentences, with_ids
from searchjob.jobs.clean import posting_for_ai
from searchjob.jobs.models import JobPosting
from searchjob.privacy import Data
from searchjob.profiles import Sheet
from searchjob.profiles.answers import add_pending_question, find_answer

_LEFTOVER = re.compile(r"\s*<[A-Z]+_\d+>")
_ATOM = r"[a-z_]+(?:\[\d+\]|\.[a-z]+)?"
_TAG = re.compile(rf"\s*\[\[\s*({_ATOM}(?:\s*\+\s*{_ATOM})*)?\s*\]\]")  # [[work[0]]], [[work[0]+patenti[0]]], [[]]
_LEAD = re.compile(r"^[.,;:!?…]+")
# segni scritti male (`[[Work 0]]`, `[[work[0]` senza chiusura, `work[0]]]`): via dal testo, e la frase non ha voce
_STRAY = re.compile(rf"\s*\[\[[^\[\].!?\n]{{0,40}}(?:\[\d*\][^\[\].!?\n]{{0,40}})*\]\]|\s*\[\[[^\s.,;:!?]*"
                    rf"|(?<![\w\]])[a-z_]+(?:\[\d+\]|\.[a-z]+)(?:\+{_ATOM})*\]\]")  # «disposizione]]» perde solo «]]»


class Letter(list[str]):
    """I paragrafi della lettera, puliti, come sempre; `cited`: le frasi con la voce della scheda citata dal
    Copywriter (spec dell'invio §6.5), per la verifica dei fatti prima dell'invio da solo."""
    cited: tuple[Cited, ...] = ()


def cited_of(paragraphs: list[str]) -> tuple[Cited, ...]:
    """I riferimenti di una lettera del Copywriter; nessuno per una lettera scritta altrove (es. dal capo)."""
    return paragraphs.cited if isinstance(paragraphs, Letter) else ()


def _cite(paragraph: str) -> list[Cited]:
    """Un paragrafo con i riferimenti `[[id]]` diviso in frasi citate; il testo senza riferimento non ne ha."""
    out: list[Cited] = []

    def add(chunk: str, ref: str | None) -> None:
        clean = _STRAY.sub("", chunk).replace("[[", "").replace("]]", "")
        if clean != chunk:  # mai un segno nel testo che parte
            chunk, ref = re.sub(r"\s+([.,;:!?…])", r"\1", clean), None
        chunk = chunk.strip()
        if out and (lead := _LEAD.match(chunk)):  # «… Nord [[work[0]]].»: il punto è della frase di prima
            out[-1] = Cited(out[-1].text + lead.group(), out[-1].ref)
            chunk = chunk[lead.end():].strip()
        if ref is not None and chunk:
            out.append(Cited(chunk, ref))
        else:
            out.extend(Cited(s) for s in sentences(chunk))

    pos = 0
    for m in _TAG.finditer(paragraph):
        add(paragraph[pos:m.start()], re.sub(r"\s+", "", m.group(1)) if m.group(1) else None)
        pos = m.end()
    add(paragraph[pos:], None)
    return out


def write_letter(session: Session, profile: Any, job: JobPosting, variante: str | None = None, *,
                 fixes: list[str] | None = None) -> Letter:
    """`variante` (esperimento «lettera»): «breve» o «lunga», spiegate nel system prompt del Copywriter.
    `fixes`: le debolezze trovate dal Selezionatore o dalla verifica dei fatti, da correggere riscrivendo (spec
    dell'invio §4.7, §6.5). Il Copywriter cita la voce della scheda dopo ogni frase con un fatto (`riferimenti`)."""
    sheet = Sheet.model_validate(profile.sheet or {})
    payload: dict[str, Any] = {"profilo": with_ids(sheet), "annuncio": posting_for_ai(job), "riferimenti": True}
    if variante:
        payload["variante"] = variante
    if fixes:
        payload["da_correggere"] = fixes
    result = run_role("copywriter", payload, profile_id=profile.id, session=session, data=Data.PERSONAL_TEXT)
    cited = [_cite(_LEFTOVER.sub("", p)) for p in result.get("paragraphs", [])]
    letter = Letter(" ".join(c.text for c in para) for para in cited if para)
    letter.cited = tuple(c for para in cited for c in para)
    violations = check_fidelity(sheet, "\n".join(letter))
    if violations:
        agent_errors.record(session, "copywriter", "bozza_non_fedele", "Lettera: " + agent_errors.describe(violations),
                            profile_id=profile.id)
        raise FidelityError(violations)
    return letter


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
