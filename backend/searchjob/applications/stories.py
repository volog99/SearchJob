"""Storie STAR+R e scheda dopo il colloquio (spec CV e colloqui §6).

Il Coach propone le storie dalle esperienze della scheda; ogni campo che non trova riscontro nel profilo
(fatti, numeri) resta vuoto e la storia resta da confermare. L'associazione domanda → storia è locale."""

import json
import re
from typing import Any

from sqlmodel import Session, select

from searchjob.ai.runner import run_role
from searchjob.applications.models import Application, InterviewDebrief
from searchjob.cv.fidelity import check_fidelity
from searchjob.cv.keywords import _lemmas
from searchjob.profiles.answers import Answer, normalize_question
from searchjob.profiles.sheet import Sheet
from searchjob.profiles.stories import Story

FIELDS = ("situazione", "compito", "azione", "risultato", "riflessione")
MAX_STORIES = 10
_NUM = re.compile(r"\d+")
_GENERIC = {"avere", "essere", "stare", "fare", "dire", "parlare", "parli", "come", "quale", "quali", "volta",
            "cosa", "quando", "perche", "lavoro", "esempio"}


def _roots(text: str) -> set[str]:
    """Radici (prime 6 lettere dei lemmi) senza parole generiche: «organizza» ~ «organizzazione»."""
    return {w[:6] for forms in _lemmas(text) for w in forms if len(w) > 3 and w not in _GENERIC}


class NoExperience(ValueError):
    """Senza esperienze nella scheda non si propongono storie."""


def _sheet_numbers(sheet: Sheet) -> set[str]:
    """Numeri della scheda, uno per uno (senza recapiti): «20» non vale perché c'è «2020»."""
    return set(_NUM.findall(json.dumps(sheet.model_dump(mode="json", exclude={"basics"}), ensure_ascii=False)))


def _grounded(sheet: Sheet, numbers: set[str], text: str) -> bool:
    """Testo ammesso solo se non aggiunge fatti: verifica di fedeltà e numeri già presenti nel profilo."""
    return not check_fidelity(sheet, text) and all(n in numbers for n in _NUM.findall(text))


def propose_stories(session: Session, profile: Any) -> list[Story]:
    sheet = Sheet.model_validate(profile.sheet or {})
    if not sheet.work:
        raise NoExperience("Aggiungi almeno un'esperienza alla scheda: le storie nascono dalle tue esperienze")
    out = run_role("coach_colloquio", {"compito": "storie", "scheda": sheet.model_dump(mode="json", exclude_none=True)},
                   profile_id=profile.id, session=session, skills=["storie"])
    corpus = _sheet_numbers(sheet)
    skills = {s.name for s in sheet.skills if s.name}
    stories: list[Story] = []
    for item in (out.get("storie") or [])[:MAX_STORIES]:
        if not isinstance(item, dict) or not item.get("titolo"):
            continue
        fields = {f: (str(item.get(f) or "").strip()) for f in FIELDS}
        if blocked := [f for f, v in fields.items() if v and not _grounded(sheet, corpus, v)]:
            from searchjob.agent_errors import service as agent_errors

            agent_errors.record(session, "coach_colloquio", "bozza_non_fedele",
                                f"Storia: campi {', '.join(blocked)} non fedeli alla scheda", profile_id=profile.id)
        fields = {f: ("" if f in blocked else v) for f, v in fields.items()}
        index = item.get("esperienza")
        story = Story(profile_id=profile.id, titolo=str(item["titolo"])[:200], confermata=False,
                      esperienza=index if isinstance(index, int) and 0 <= index < len(sheet.work) else None,
                      competenze=[c for c in item.get("competenze") or [] if c in skills], **fields)
        session.add(story)
        stories.append(story)
    session.commit()
    for story in stories:
        session.refresh(story)
    return stories


def _story_words(story: Story) -> set[str]:
    return _roots(" ".join([story.titolo, *story.competenze, story.situazione, story.compito, story.azione]))


def match_stories(questions: list[str], stories: list[Story]) -> dict[int, str]:
    """Per ogni domanda la storia confermata con più parole in comune (lemmi); nessuna se non c'è affinità."""
    confirmed = [s for s in stories if s.confermata]
    found: dict[int, str] = {}
    for i, question in enumerate(questions):
        words = _roots(question)
        best = max(confirmed, key=lambda s: len(words & _story_words(s)), default=None)
        if best is not None and words & _story_words(best):
            found[i] = best.titolo
    return found


def debrief(session: Session, app: Application, data: dict[str, Any]) -> InterviewDebrief:
    """Salva la riflessione; le domande nuove entrano nella Banca risposte come bozze da completare."""
    questions = [q.strip() for q in data.get("domande") or [] if isinstance(q, str) and q.strip()]
    note = InterviewDebrief(application_id=app.id, domande=questions, bene=str(data.get("bene") or ""),
                            migliorare=str(data.get("migliorare") or ""),
                            storie_usate=[str(s) for s in data.get("storie_usate") or []])
    session.add(note)
    known = {a.question_norm for a in session.exec(select(Answer).where(Answer.profile_id == app.profile_id))}
    for question in questions:
        norm = normalize_question(question)
        if norm and norm not in known:
            session.add(Answer(profile_id=app.profile_id, question=question, question_norm=norm, answer="",
                               origin="colloquio", pending=True))
            known.add(norm)
    session.commit()
    session.refresh(note)
    return note
