"""Corsi proposti per le competenze che mancano (spec funzioni utili §2.8): al clic su «Proponi corsi», oppure una
volta a settimana se l'utente lo accende (spento di serie). Alla ricerca web vanno solo competenza e regione."""

import logging
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.affinity import skills
from searchjob.core import task_labels, tasks
from searchjob.core.config import settings
from searchjob.courses import search as courses
from searchjob.courses.models import CourseResult
from searchjob.courses.summary import ESTIMATE_TOKENS
from searchjob.jobs.websearch import SearchBackend
from searchjob.profiles import Preferences
from searchjob.profiles.models import Profile

KIND = "corsi.proposte"
MAX_SKILLS = 5
MAX_ITEMS = 15
EVERY = timedelta(days=7)
NO_MISSING = "Negli annunci raccolti non ti manca nessuna competenza tra le più richieste."
NOTHING = "Nessun corso trovato per le competenze che ti mancano: riprova più avanti."
_last_check = float("-inf")
logger = logging.getLogger(__name__)


class SuggestOut(BaseModel):
    items: list[courses.CourseItem] = []
    notice: str | None = None
    links: list[courses.SearchLink] = []
    summary_tokens: int = ESTIMATE_TOKENS


def _ranked(items: list[courses.CourseItem]) -> list[courses.CourseItem]:
    best: dict[str, courses.CourseItem] = {}
    for item in sorted(items, key=lambda i: -i.score):
        best.setdefault(item.url, item)
    return list(best.values())[:MAX_ITEMS]


def suggest(session: Session, profile: Any, *, backend: SearchBackend | None = None, now: datetime | None = None,
            max_age: timedelta = courses.KEEP) -> SuggestOut:
    """Le prime 5 competenze «manca» diventano ricerche."""
    view = skills.prepare(session, profile)  # se le competenze non sono pronte le mette in preparazione
    if view.status != "ok" or not view.items:
        return SuggestOut(notice=view.message or None)
    missing = [i.course_query for i in view.items if not i.have][:MAX_SKILLS]
    if not missing:
        return SuggestOut(notice=NO_MISSING)
    found: list[courses.CourseItem] = []
    failed: list[str] = []
    for gap in missing:
        try:
            out = courses.search(session, profile, gap, backend=backend, now=now, kind="proposta", max_age=max_age,
                                 missing=tuple(missing))
        except Exception:  # noqa: BLE001 - un errore su una competenza resta su quella
            logger.exception("Proposta di corsi non riuscita")
            session.rollback()
            failed.append(gap)
            continue
        found += [i for i in out.items if not i.fallback]
    items = _ranked(found)
    notice = f"Ricerca non riuscita per: {', '.join(failed)}" if failed else (None if items else NOTHING)
    return SuggestOut(items=items, notice=notice, links=courses.links_for(missing[0]))


def saved(session: Session, profile: Any, *, now: datetime | None = None) -> SuggestOut:
    """Le proposte già trovate, senza rete: si leggono aprendo la pagina."""
    now = now or datetime.now(UTC)
    rows = session.exec(select(CourseResult).where(CourseResult.profile_id == profile.id,
                                                   CourseResult.kind == "proposta")).all()
    fresh = [r for r in rows if courses.aware(r.found_at) > now - courses.KEEP]
    missing = tuple(dict.fromkeys(r.gap for r in fresh))
    return SuggestOut(items=_ranked(courses.present(profile, fresh, missing, now)[0]))


def submit_due(session: Session, *, now: datetime | None = None) -> int:
    """Mette in coda le proposte dei profili con l'interruttore acceso e senza un giro negli ultimi 7 giorni."""
    now = now or datetime.now(UTC)
    recent = session.exec(select(tasks.Task).where(tasks.Task.kind == KIND,
                                                   col(tasks.Task.created_at) > now - EVERY)).all()
    done = {t.payload.get("profile_id") for t in recent}
    due = [str(p.id) for p in session.exec(select(Profile)).all()
           if str(p.id) not in done and Preferences.model_validate(p.preferences or {}).courses_weekly]
    session.commit()  # `submit` scrive con una sessione propria
    for profile_id in due:
        tasks.submit(KIND, {"profile_id": profile_id})
    return len(due)


def run_weekly(payload: dict[str, Any]) -> dict[str, Any]:
    with Session(tasks._engine()) as session:
        profile = session.get(Profile, uuid.UUID(payload["profile_id"]))
        # l'interruttore può essere stato spento mentre il lavoro era in coda
        if profile is None or not Preferences.model_validate(profile.preferences or {}).courses_weekly:
            return {"found": 0}
        # nel lavoro settimanale le competenze si preparano qui, altrimenti il giro andrebbe a vuoto
        skills.run_prepare({"profile_id": payload["profile_id"]})
        tasks.report(95, "Cerco corsi per le competenze che mancano")
        return {"found": len(suggest(session, profile, max_age=EVERY - timedelta(hours=1)).items)}


def poll_courses() -> None:
    global _last_check
    if time.monotonic() - _last_check < 3600:
        return
    _last_check = time.monotonic()
    with Session(tasks._engine()) as session:
        submit_due(session)


task_labels.LABELS[KIND] = "Proposte di corsi"
tasks.register(KIND, run_weekly, lane="background")
if settings.SCHEDULE_SEARCH:
    tasks.register_periodic(poll_courses)
