"""Lettera di presentazione (Copywriter) e risposte ai form: solo fatti della scheda e della banca risposte."""

import hashlib
import re
from typing import Any

from sqlmodel import Session

from searchjob.agent_errors import service as agent_errors
from searchjob.ai.runner import run_role
from searchjob.cv import (
    WHOLE_SHEET,
    Cited,
    FidelityError,
    align,
    check_fidelity,
    facts_beyond,
    provenance,
    sentences,
    unsupported,
    with_ids,
)
from searchjob.jobs.clean import clean_text, posting_for_ai
from searchjob.jobs.models import JobPosting
from searchjob.privacy import Data
from searchjob.profiles import Missing, Resolved, Sheet
from searchjob.profiles.answers import add_pending_question, find_answer

_LEFTOVER = re.compile(r"\s*<[A-Z]+_\d+>")
_ATOM = r"[a-z_]+(?:\[\d+\]|\.[a-z]+)?"
_TAG = re.compile(rf"\s*\[\[\s*({_ATOM}(?:\s*\+\s*{_ATOM})*)?\s*\]\]")  # [[work[0]]], [[work[0]+patenti[0]]], [[]]
_LEAD = re.compile(r"^[.,;:!?…]+")
# segni scritti male (`[[Work 0]]`, `[[work[0]` senza chiusura, `work[0]]]`): via dal testo, e la frase non ha voce
_STRAY = re.compile(rf"\s*\[\[[^\[\].!?\n]{{0,40}}(?:\[\d*\][^\[\].!?\n]{{0,40}})*\]\]|\s*\[\[[^\s.,;:!?]*"
                    rf"|(?<![\w\]])[a-z_]+(?:\[\d+\]|\.[a-z]+)(?:\+{_ATOM})*\]\]")  # «disposizione]]» perde solo «]]»
# Solo la motivazione, riconosciuta in positivo: «perché hai lasciato il lavoro?» chiede un fatto che non abbiamo
_MOTIVATION = re.compile(
    r"perch[eé] (vuoi|vorresti|ti (candidi|interess|piace)|(la )?nostra|proprio noi|(questa|questo) "
    r"(azienda|posizione|ruolo|lavoro|offerta|opportunit))|\bmotivazion|cosa ti (attira|spinge|motiva|interessa)|"
    r"why (do you want|are you (applying|interested)|us\b|this (role|company|position))|what (attracts|motivates) you",
    re.I)
OPEN_SENTENCES = 3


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


def _letter_supported(sheet: Sheet, letter: list[str], text: str) -> bool:
    """La lettera è verificata: con i riferimenti del Copywriter ogni fatto sta nella voce citata (I2); una lettera
    senza riferimenti (scritta o corretta dal capo) va bene se ogni fatto sta da qualche parte nella scheda."""
    cited = cited_of(letter)
    items = align(text, cited) if cited else [Cited(s, WHOLE_SHEET) for s in sentences(text)]
    return not check_fidelity(sheet, text) and not unsupported(provenance(sheet, items))


def open_answer(session: Session, profile: Any, question: str, letter: list[str]) -> Resolved | Missing:
    """Risposta aperta di motivazione (§4.5 punto 4): 2–3 frasi con i soli fatti della lettera già verificata, che
    superano la fedeltà. Ogni altro caso è `Missing` e passa al capo."""
    missing = Missing(question=question)
    sheet = Sheet.model_validate(profile.sheet or {})
    text = "\n".join(letter).strip()
    if not (text and _MOTIVATION.search(question)) or not _letter_supported(sheet, letter, text):
        return missing
    result = run_role("copywriter",
                      {"compito": "risposta_aperta", "domanda": clean_text(question)[0], "lettera": list(letter)},
                      profile_id=profile.id, session=session, skills=["risposta_aperta"], data=Data.PERSONAL_TEXT)
    # i segni `[[…]]` non arrivano mai nel modulo: la risposta non cita voci, i suoi fatti devono stare nella lettera
    parts = [p for raw in result.get("paragraphs", [])
             if (p := " ".join(c.text for c in _cite(_LEFTOVER.sub("", raw))).strip())]
    answer = " ".join(parts)
    if not parts or len(sentences(answer)) > OPEN_SENTENCES:
        return missing
    violations = check_fidelity(sheet, answer)
    whole = [Cited(s, WHOLE_SHEET) for s in sentences(answer)]
    if violations or unsupported(provenance(sheet, whole)) or facts_beyond(sheet, answer, text):
        why = agent_errors.describe(violations) if violations else "contiene fatti che non sono nella lettera"
        agent_errors.record(session, "copywriter", "bozza_non_fedele", f"Risposta aperta: {why}",
                            profile_id=profile.id)
        return missing
    return Resolved(answer, "lettera", letter_ref(letter))


def letter_ref(letter: list[str]) -> str:
    """L'impronta della lettera da cui nasce una risposta aperta: il cancello finale la confronta con la lettera
    salvata nell'anteprima del modulo (`final_check`)."""
    text = "\n".join(letter).strip()
    return f"lettera:{hashlib.sha256(text.encode()).hexdigest()[:16]}"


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
