"""Annuncio incollato a mano (link o testo): estrazione e valutazione con il ruolo Valutatore."""

import re
import urllib.robotparser
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

import httpx
from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.jobs.backfill import enrich
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.jobs.score import scam_signals, score_job
from searchjob.privacy import sanitize_external
from searchjob.profiles import Preferences

if TYPE_CHECKING:
    from searchjob.jobs.limits import Limits
from searchjob.profiles import Sheet
from searchjob.settings.service import get_settings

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
def robots_for(url: str, client: httpx.Client,
               robots_cache: dict[str, urllib.robotparser.RobotFileParser] | None = None
               ) -> urllib.robotparser.RobotFileParser:
    """robots.txt del sito di `url` (letto una volta per sito con `robots_cache`). 401/403 vale come divieto;
    un robots.txt irraggiungibile o assente consente tutto, come per i motori di ricerca."""
    from searchjob.jobs import webpolicy
    from searchjob.jobs.sources import (
        jsonld,  # import ritardato: jsonld importa questo modulo
    )

    parts = urlsplit(url)
    if (cached := (robots_cache or {}).get(parts.netloc)) is not None:
        return cached
    robots = urllib.robotparser.RobotFileParser()
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    jsonld.limiter.wait(robots_url)
    try:
        r = webpolicy.safe_get(client, robots_url)
        lines = r.text.splitlines() if r.status_code == 200 else []
        if r.status_code in (401, 403):
            lines = ["User-agent: *", "Disallow: /"]
    except httpx.HTTPError:
        lines = []
    robots.parse(lines)
    if robots_cache is not None:
        robots_cache[parts.netloc] = robots
    return robots


class RobotsDisallowed(PermissionError):
    """robots.txt vieta la pagina `url` (anche quella raggiunta con un redirect)."""

    def __init__(self, url: str) -> None:
        super().__init__("Il sito non consente la lettura automatica di questa pagina: incolla il testo dell'annuncio")
        self.url = url


def fetch_response(url: str, client: httpx.Client | None = None,
                   robots_cache: dict[str, urllib.robotparser.RobotFileParser] | None = None, *,
                   respect_robots: bool = True, lim: Limits | None = None,
                   headers: dict[str, str] | None = None) -> httpx.Response:
    """GET di una pagina pubblica se robots.txt lo consente, con il ritmo per dominio (anche file binari).
    robots.txt che risponde 401/403 vale come divieto. `robots_cache` evita di rileggerlo.
    `respect_robots=False` solo se l'utente ha spento l'interruttore con conferma (Limiti delle fonti)."""
    from searchjob.jobs import webpolicy
    from searchjob.jobs.sources import (
        jsonld,  # import ritardato: jsonld importa questo modulo
    )

    if webpolicy.never_read(url, lim):  # al primo passo, non solo dopo un redirect
        raise PermissionError("Questo sito non si legge in automatico (portale escluso o aggregatore): "
                              "incolla il testo dell'annuncio")
    owned = client is None
    client = client or httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT})
    cache = robots_cache if robots_cache is not None else {}

    def allowed_then_wait(target: str) -> None:  # anche a ogni redirect: robots.txt del nuovo host prima della pagina
        if respect_robots and not robots_for(target, client, cache).can_fetch(USER_AGENT, target):
            raise RobotsDisallowed(target)
        jsonld.limiter.wait(target)

    try:
        allowed_then_wait(url)
        response = webpolicy.safe_get(client, url, headers=headers, before_redirect=allowed_then_wait)
        response.raise_for_status()
        return response
    finally:
        if owned:
            client.close()


def fetch_page(url: str, client: httpx.Client | None = None,
               robots_cache: dict[str, urllib.robotparser.RobotFileParser] | None = None, *,
               respect_robots: bool = True, lim: Limits | None = None) -> str:
    """Testo di una pagina pubblica (vedi `fetch_response`)."""
    return fetch_response(url, client, robots_cache, respect_robots=respect_robots, lim=lim).text[:500_000]


def _structured(jsonld: list[str] | None, url: str | None) -> dict[str, Any]:
    """Primo JobPosting dei blocchi JSON-LD mandati dal pulsante dei preferiti (spec otto funzioni §2.2)."""
    from searchjob.jobs.sources.jsonld import extract_jobpostings

    page = "".join(f'<script type="application/ld+json">{b}</script>' for b in (jsonld or [])[:20])
    found = extract_jobpostings(page, url or "") if page else []
    return found[0].model_dump(include=set(JobPosting.model_fields)) if found else {}


def import_manual(session: Session, profile: Any, url: str | None, text: str | None,
                  jsonld: list[str] | None = None) -> tuple[Job, JobMatch]:
    raw = text or fetch_page(url or "")
    clean, flags = sanitize_external(raw)
    from searchjob.jobs.contacts import (
        strip_people,  # import ritardato: contacts importa questo modulo
    )

    sheet = Sheet.model_validate(profile.sheet or {})
    prefs = Preferences.model_validate(profile.preferences or {})
    result = run_role("valutatore", {"annuncio": strip_people(clean)[:20000],
                                     "profilo": sheet.model_dump(mode="json", exclude_none=True),
                                     "preferenze": prefs.for_ai()},
                      profile_id=profile.id, session=session)
    posting_data = dict(result.get("posting") or {})
    smin, smax, unit = parse_salary_it(posting_data.pop("salary_text", None))
    description = posting_data.pop("description", None) or clean[:4000]
    for key in ("salary_min", "salary_max", "salary_unit", "url"):  # campi decisi qui, non dall'AI
        posting_data.pop(key, None)
    posting = JobPosting(**posting_data, salary_min=smin, salary_max=smax, salary_unit=unit, url=url,
                         description=description)
    for key, value in _structured(jsonld, url).items():  # dati strutturati della pagina: riempiono i vuoti
        if value not in (None, "", []) and (key == "expires_at" or getattr(posting, key) in (None, "", [])):
            setattr(posting, key, value)  # la scadenza della pagina vale più di quella letta dall'AI
    job = Job(profile_id=profile.id, url=url, raw_text=clean, data=posting.model_dump(), status="pronto")
    enrich(job)  # mansione e requisiti, una sola volta e senza AI
    session.add(job)
    session.flush()
    scam = list(dict.fromkeys(scam_signals(posting, clean) + list(result.get("scam_flags") or []) + flags))
    match = score_job(profile, job.id, posting, cfg=get_settings(session), ai_fit=int(result.get("fit", 0)), pros=result.get("pros") or [],
                      gaps=result.get("gaps") or [], scam_flags=scam)
    session.add(match)
    session.commit()
    from searchjob.jobs.contacts import save_contacts

    save_contacts(session, job)  # contatti dell'annuncio anche per l'importazione manuale (e in rubrica)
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
        job, match = import_manual(session, profile, payload.get("url"), payload.get("text"), payload.get("jsonld"))
        return {"job_id": str(job.id), "score": match.score}


def _register() -> None:
    from searchjob.core import tasks

    tasks.register("job.import", run_import_task, lane="interactive")


_register()
