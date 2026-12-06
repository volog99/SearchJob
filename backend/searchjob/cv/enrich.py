# Adattato da Resume-Matcher/apps/backend/app/services (enrichment, Apache-2.0): domande e punti aggiunti
"""«Rafforza il CV» (spec Fase 11 §F): al massimo 6 domande sulle esperienze vaghe, poi punti nuovi scritti solo
con le risposte. Ogni punto passa la verifica di fedeltà; i numeri devono comparire nelle risposte o nella voce."""

import re
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.cv.fidelity import check_fidelity
from searchjob.cv.settings import load
from searchjob.profiles import Patch, Sheet, Skill, Source
from searchjob.profiles.proposals import Proposal

ROLE = "rafforza_cv"
MAX_QUESTIONS, MAX_POINTS = 6, 4
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


class Question(BaseModel):
    esperienza: str
    titolo: str
    domanda: str
    esempio: str | None = None


class Answer(BaseModel):
    esperienza: str
    domanda: str
    risposta: str


class EnrichResult(BaseModel):
    proposals: list[Proposal]
    discarded: int


def _title(item: Any) -> str:
    return " — ".join(x for x in (item.position, item.name) if x) or "Esperienza"


def ask_questions(session: Session, profile: Any, only: str | None = None, focus: str | None = None) -> list[Question]:
    """`only`: una sola esperienza («Rendi più concreto» su un campo); `focus`: il punto da rafforzare."""
    sheet = Sheet.model_validate(profile.sheet or {})
    items = {f"exp_{i}": w for i, w in enumerate(sheet.work) if only is None or only == f"exp_{i}"}
    if not items:
        return []  # niente da rafforzare: nessuna chiamata AI
    payload: dict[str, Any] = {"esperienze": [{"id": key, "ruolo": w.position, "azienda": w.name,
                                               "punti": w.highlights, "descrizione": w.summary}
                                              for key, w in items.items()]}
    if focus and focus.strip():
        payload["punto_da_rafforzare"] = focus.strip()[:300]
    out = run_role(ROLE, payload, profile_id=profile.id, session=session, skills=["domande"])
    questions = [Question(esperienza=q["esperienza"], titolo=_title(items[q["esperienza"]]), domanda=q["domanda"],
                          esempio=q.get("esempio")) for q in out.get("domande") or [] if q.get("esperienza") in items]
    return questions[:MAX_QUESTIONS]


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[^\w]", " ", text.lower()).split())


def _faithful(point: str, facts: str, master: Sheet) -> bool:
    """Ogni numero del punto è nelle risposte o nella voce; nessun attestato, patente o anno inventato."""
    numbers = {n.replace(",", ".") for n in _NUMBER.findall(facts)}
    if any(n.replace(",", ".") not in numbers for n in _NUMBER.findall(point)):
        return False
    return not check_fidelity(master, point)


def write_points(session: Session, profile: Any, answers: list[Answer]) -> EnrichResult:
    sheet = Sheet.model_validate(profile.sheet or {})
    by_item: dict[str, list[Answer]] = {}
    for a in answers:
        if a.risposta.strip() and a.esperienza.startswith("exp_"):
            by_item.setdefault(a.esperienza, []).append(a)
    proposals: list[Proposal] = []
    discarded = 0
    for key, given in by_item.items():
        index = int(key.removeprefix("exp_")) if key.removeprefix("exp_").isdigit() else -1
        if not 0 <= index < len(sheet.work):
            continue
        item = sheet.work[index]
        replies = "\n".join(f"{a.domanda} {a.risposta}" for a in given)
        out = run_role(ROLE, {"esperienza": _title(item), "punti_attuali": item.highlights,
                              "risposte": [{"domanda": a.domanda, "risposta": a.risposta} for a in given]},
                       profile_id=profile.id, session=session, skills=["punti"])
        # le risposte sono fatti ammessi: entrano nella scheda di confronto solo per questa verifica
        master = sheet.model_copy(update={"skills": [*sheet.skills, Skill(name=replies)]})
        facts = " ".join([replies, item.position or "", item.name or "", item.summary or "", *item.highlights])
        existing = {_norm(h) for h in item.highlights}
        kept: list[str] = []
        for point in (out.get("punti") or [])[:MAX_POINTS]:
            point = str(point).strip()
            if not point or _norm(point) in existing or point in kept:
                continue
            if _faithful(point, facts, master):
                kept.append(point)
            else:
                discarded += 1
        if kept:
            patch = Patch(op="update", path=f"work/{index}", value={"highlights": [*item.highlights, *kept]},
                          source=Source(manual=True))
            proposals.append(Proposal(profile_id=profile.id, patch=patch.model_dump(mode="json")))
    session.add_all(proposals)
    session.commit()
    for p in proposals:
        session.refresh(p)
    return EnrichResult(proposals=proposals, discarded=discarded)


def add_known_skill(session: Session, profile: Any, name: str) -> None:
    """«Lo so fare» dal controllo ATS: competenza «inserita da te», ricordata per il coach dei colloqui."""
    name = " ".join(name.split())
    if not name:
        raise ValueError("Scrivi la competenza")
    sheet = dict(profile.sheet or {})
    skills = list(sheet.get("skills") or [])
    if not any(_norm(str(s.get("name") or "")) == _norm(name) for s in skills if isinstance(s, dict)):
        skills.append({"name": name, "source": {"manual": True}})
    sheet["skills"] = skills
    settings = load(profile)
    if not any(_norm(c) == _norm(name) for c in settings.confirmed):
        settings.confirmed.append(name)
    profile.sheet = Sheet.model_validate(sheet).model_dump(mode="json", exclude_none=True)
    profile.cv_settings = settings.model_dump(mode="json")
    session.add(profile)
    session.commit()
