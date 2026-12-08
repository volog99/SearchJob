"""Corsi proposti per le competenze che mancano (spec funzioni utili §2.8): al clic su «Proponi corsi», oppure una
volta a settimana se l'utente lo accende (spento di serie). Alla ricerca web vanno solo competenza e regione."""

import logging
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.affinity import prepare_skills, run_prepare_skills
from searchjob.core import task_labels, tasks
from searchjob.core.config import settings
from searchjob.courses import search as courses
from searchjob.courses.models import CourseResult
from searchjob.courses.summary import ESTIMATE_TOKENS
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
    hidden: int = 0


def _view(session: Session, profile: Any, now: datetime, gaps: list[str] | None = None) -> SuggestOut:
    """Le proposte salvate (di tutte le competenze o di `gaps`): un corso trovato per due competenze vale una volta."""
    rows = session.exec(select(CourseResult).where(CourseResult.profile_id == profile.id,
                                                   CourseResult.kind == "proposta")).all()
    keys = None if gaps is None else {courses.key_of(g) for g in gaps}
    fresh = [r for r in rows if courses.aware(r.found_at) > now - courses.KEEP and (keys is None or r.gap in keys)]
    unique = list({r.url: r for r in fresh}.values())
    items, hidden = courses.present(profile, unique, tuple(dict.fromkeys(r.gap for r in fresh)), now)
    names = gaps if gaps is not None else sorted({r.gap for r in fresh})
    return SuggestOut(items=items[:MAX_ITEMS], hidden=hidden, notice=courses.hidden_notice(hidden),
                      links=[link for name in names for link in courses.links_for(name)])


def suggest(session: Session, profile: Any, *, backend: courses.Backend | None = None, now: datetime | None = None,
            max_age: timedelta = courses.KEEP) -> SuggestOut:
    """Le prime 5 competenze «manca» diventano ricerche."""
    now = now or datetime.now(UTC)
    view = prepare_skills(session, profile)  # se le competenze non sono pronte le mette in preparazione
    if view.status != "ok" or not view.items:
        return SuggestOut(notice=view.message or None)
    missing = [i.course_query for i in view.items if not i.have][:MAX_SKILLS]
    if not missing:
        return SuggestOut(notice=NO_MISSING)
    failed: list[str] = []
    for gap in missing:
        try:
            one = courses.search(session, profile, gap, backend=backend, now=now, kind="proposta", max_age=max_age,
                                 missing=tuple(missing))
            if courses.INCOMPLETE in (one.notice or ""):
                failed.append(gap)
        except Exception:  # noqa: BLE001 - un errore su una competenza resta su quella
            logger.exception("Proposta di corsi non riuscita")
            session.rollback()
            failed.append(gap)
    out = _view(session, profile, now, missing)
    notes = [f"Ricerca non riuscita per: {', '.join(failed)}" if failed else None, out.notice,
             None if out.items or out.hidden or failed else NOTHING]
    out.notice = ". ".join(n for n in notes if n) or None
    return out


def saved(session: Session, profile: Any, *, now: datetime | None = None) -> SuggestOut:
    """Le proposte già trovate, senza rete: si leggono aprendo la pagina."""
    return _view(session, profile, now or datetime.now(UTC))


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
        run_prepare_skills({"profile_id": payload["profile_id"]})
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
