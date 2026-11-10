"""Scheda di preparazione al colloquio: domande probabili, punti forti, lacune. Le tracce di risposta non
fedeli alla scheda vengono tolte (mai corrette dall'AI)."""

import json
import re
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, select

from searchjob.ai.runner import run_role
from searchjob.applications.models import Application, InterviewPrep
from searchjob.applications.stories import match_stories
from searchjob.core import tasks
from searchjob.core.db import engine
from searchjob.cv.fidelity import check_fidelity
from searchjob.cv.settings import load as load_cv_settings
from searchjob.jobs.legal import legal
from searchjob.jobs.models import Job
from searchjob.privacy.sanitize import sanitize_external
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet
from searchjob.profiles.stories import Story


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) >= 5}


def _in_posting(text: Any, posting: dict) -> bool:
    """La descrizione dell'azienda regge solo se le sue parole sono (quasi tutte) nel testo dell'annuncio."""
    if not isinstance(text, str) or not text.strip():
        return False
    words, source = _words(text), _words(json.dumps(posting, ensure_ascii=False))
    return bool(words) and len(words & source) >= 0.8 * len(words)


def prepare_interview(session: Session, profile: Any, app: Application, *, regenerate: bool = False) -> InterviewPrep:
    current = session.get(InterviewPrep, app.id)
    if current is not None and not regenerate:
        return current  # una sola chiamata AI per candidatura, salvo rigenerazione esplicita
    job = session.get(Job, app.job_id)
    sheet = Sheet.model_validate(profile.sheet or {})
    posting = dict(job.data) if job else {}
    if posting.get("description"):
        posting["description"] = sanitize_external(posting["description"])[0][:6000]
    result = run_role("coach_colloquio", {"annuncio": posting, "scheda": sheet.model_dump(mode="json", exclude_none=True),
                                          "stato": app.status, "da_dimostrare": load_cv_settings(profile).confirmed},
                      profile_id=profile.id, session=session)
    has_facts = bool(sheet.work or sheet.education or sheet.skills or sheet.patenti)
    for item in result.get("domande") or []:
        trace = item.get("traccia")
        if trace and (not has_facts or check_fidelity(sheet, trace)):
            item["traccia"] = None  # inventata o senza fatti a sostegno: tolta
    result["punti_forti"] = [p for p in result.get("punti_forti") or []
                             if has_facts and isinstance(p, str) and not check_fidelity(sheet, p)]
    company = dict(result.get("azienda") or {})
    if not _in_posting(company.get("cosa_fa"), posting):
        company["cosa_fa"] = None  # solo ciò che l'annuncio dice dell'azienda
    result["azienda"] = {**company, "fonte": "annuncio"}
    stories = list(session.exec(select(Story).where(Story.profile_id == profile.id, Story.confermata == True)))  # noqa: E712
    matched = match_stories([d.get("domanda") or "" for d in result.get("domande") or []], stories)
    for i, item in enumerate(result.get("domande") or []):
        item["storia"] = matched.get(i)  # storia da raccontare per questa domanda (locale, zero token)
    rules = legal()["dlgs_96_2026"]  # «Parlare di stipendio»: testo fisso, nessun token
    result["stipendio"] = {"domande": list(rules["domande_colloquio"]), "nota": rules["nota_colloquio"]}
    prep = current or InterviewPrep(application_id=app.id)
    prep.data, prep.created_at = result, datetime.now(UTC)
    session.add(prep)
    session.commit()
    session.refresh(prep)
    return prep


def run_prep_task(payload: dict) -> dict:
    with Session(engine) as session:
        app = session.get(Application, uuid.UUID(payload["application_id"]))
        profile = session.get(Profile, app.profile_id) if app else None
        if app is None or profile is None:
            return {"saltata": True}
        prepare_interview(session, profile, app, regenerate=True)
        return {"ok": True}


tasks.register("interview.prep", run_prep_task, lane="interactive")
