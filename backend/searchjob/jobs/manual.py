"""Annuncio incollato a mano (link o testo): estrazione e valutazione con il ruolo Valutatore."""

import re
import urllib.robotparser
from typing import Any
from urllib.parse import urlsplit

import httpx
from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.jobs.score import scam_signals, score_job
from searchjob.privacy.sanitize import sanitize_external
from searchjob.profiles.preferences import Preferences
from searchjob.profiles.sheet import Sheet

USER_AGENT = "SearchJob/1.0 (uso personale)"


def parse_salary_it(text: str | None) -> tuple[float | None, float | None, str | None]:
    if not text:
        return None, None, None
    unit = "ral" if re.search(r"\bRAL\b|lord|annu", text, re.I) else ("netto_mese" if re.search(r"nett", text, re.I) else None)
    numbers = []
    for raw in re.findall(r"\d{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+(?:,\d{2})?", text):
        value = float(raw.replace(".", "").replace(",", "."))
        if value >= 300:
            numbers.append(value)
    if not numbers:
        return None, None, None
    return min(numbers), max(numbers), unit


# Ispirato a ai-job-search/tools/robots_check.py e fetch_page.py
def fetch_page(url: str, client: httpx.Client | None = None,
               robots_cache: dict[str, urllib.robotparser.RobotFileParser] | None = None) -> str:
    """Legge una pagina se robots.txt lo consente. `robots_cache` evita di rileggere robots.txt
    per ogni pagina dello stesso dominio durante una ricerca."""
    client = client or httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": USER_AGENT})
    parts = urlsplit(url)
    robots = (robots_cache or {}).get(parts.netloc)
    if robots is None:
        robots = urllib.robotparser.RobotFileParser()
        try:
            r = client.get(f"{parts.scheme}://{parts.netloc}/robots.txt")
            robots.parse(r.text.splitlines() if r.status_code == 200 else [])
        except httpx.HTTPError:
            robots.parse([])
        if robots_cache is not None:
            robots_cache[parts.netloc] = robots
    if not robots.can_fetch(USER_AGENT, url):
        raise PermissionError("Il sito non consente la lettura automatica di questa pagina: incolla il testo dell'annuncio")
    response = client.get(url)
    response.raise_for_status()
    return response.text[:500_000]


def import_manual(session: Session, profile: Any, url: str | None, text: str | None) -> tuple[Job, JobMatch]:
    raw = text or fetch_page(url or "")
    clean, flags = sanitize_external(raw)
    sheet = Sheet.model_validate(profile.sheet or {})
    prefs = Preferences.model_validate(profile.preferences or {})
    result = run_role("valutatore", {"annuncio": clean[:20000],
                                     "profilo": sheet.model_dump(mode="json", exclude_none=True),
                                     "preferenze": prefs.model_dump(exclude_defaults=True)},
                      profile_id=profile.id, session=session)
    posting_data = dict(result.get("posting") or {})
    smin, smax, unit = parse_salary_it(posting_data.pop("salary_text", None))
    posting = JobPosting(**posting_data, salary_min=smin, salary_max=smax, salary_unit=unit, url=url,
                         description=posting_data.get("description") or clean[:4000])
    job = Job(profile_id=profile.id, url=url, raw_text=clean, data=posting.model_dump(), status="pronto")
    session.add(job)
    session.flush()
    scam = list(dict.fromkeys(scam_signals(posting, clean) + list(result.get("scam_flags") or []) + flags))
    match = score_job(profile, job.id, posting, ai_fit=int(result.get("fit", 0)), pros=result.get("pros") or [],
                      gaps=result.get("gaps") or [], scam_flags=scam)
    session.add(match)
    session.commit()
    session.refresh(job)
    session.refresh(match)
    return job, match


def run_import_task(payload: dict) -> dict:
    import uuid

    from searchjob.core.db import engine
    from searchjob.profiles.models import Profile

    with Session(engine) as session:
        profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
        if profile is None:
            return {"skipped": True}
        job, match = import_manual(session, profile, payload.get("url"), payload.get("text"))
        return {"job_id": str(job.id), "score": match.score}


def _register() -> None:
    from searchjob.core import tasks

    tasks.register("job.import", run_import_task)


_register()
