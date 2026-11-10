"""Ricerca di corsi gratuiti o finanziati per una lacuna (spec Corsi gratuiti §2): al clic, senza AI.

Alla ricerca web vanno solo la lacuna e la regione. Estrazione con regole; risultati salvati 30 giorni."""

import re
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, col, delete, select

from searchjob.core.itdates import ROME, future_dates
from searchjob.courses.models import CourseResult
from searchjob.courses.summary import ESTIMATE_TOKENS
from searchjob.jobs import webpolicy
from searchjob.jobs.geo import region_of
from searchjob.jobs.learning import courses_for
from searchjob.jobs.websearch import SearchBackend, get_backend
from searchjob.profiles.preferences import Preferences

KEEP = timedelta(days=30)
_FREE = re.compile(r"gratuit|finanziat|\bgol\b|fse\s?\+|\bfse\b|voucher|garanzia giovani|senza costi|a costo zero", re.I)
_DEADLINE_NEAR = re.compile(r"entro il|scadenz|iscrizion\w* (?:fino|entro|aperte fino)|termine", re.I)
_PREFERRED = (r"\.gov\.it$", r"^(?:www\.)?regione\.[a-z-]+\.it$", r"siisl\.lavoro\.gov\.it$")


class CourseItem(BaseModel):
    id: uuid.UUID | None = None
    title: str
    provider: str | None = None
    url: str
    free: bool = False
    deadline: date | None = None
    fallback: bool = False
    summary: dict[str, Any] | None = None  # riassunto AI già chiesto


class CoursesOut(BaseModel):
    items: list[CourseItem]
    fallback: bool = False
    notice: str | None = None
    summary_tokens: int = 0  # tetto di token per «Riassumi con l'AI» (mostrato prima del clic)


def _town(profile: Any) -> str | None:
    location = ((profile.sheet or {}).get("basics") or {}).get("location") or {}
    return Preferences.model_validate(profile.preferences or {}).zone or location.get("city")


def query_for(gap: str, region: str | None) -> str:
    return f'corso gratuito {gap} {region or "Italia"} GOL OR "finanziato" OR "Regione"'


def _deadline(text: str, now: datetime) -> date | None:
    for pos, when in future_dates(text.lower(), now):
        if _DEADLINE_NEAR.search(text[max(0, pos - 40):pos].lower()):
            return when.date()
    return None


def _rank(item: CourseResult) -> tuple[int, int]:
    preferred = any(re.search(p, item.provider or "") for p in _PREFERRED)
    return (0 if item.free else 1, 0 if preferred else 1)


def search(session: Session, profile: Any, gap: str, *, backend: SearchBackend | None = None,
           now: datetime | None = None) -> CoursesOut:
    now = now or datetime.now(UTC)
    key = " ".join(gap.lower().split())[:120]
    town = _town(profile)
    region = region_of(town)
    notice = None if town else "Comune della scheda mancante: ricerca nazionale"
    rows = session.exec(select(CourseResult).where(CourseResult.profile_id == profile.id, CourseResult.gap == key)).all()
    fresh = [r for r in rows if (r.found_at if r.found_at.tzinfo else r.found_at.replace(tzinfo=UTC)) > now - KEEP]
    if not fresh:
        session.exec(delete(CourseResult).where(col(CourseResult.profile_id) == profile.id,  # type: ignore[call-overload]
                                                col(CourseResult.gap) == key))
        results = (backend or get_backend()).search(query_for(gap, region), max_results=10)
        for r in results:
            if webpolicy.never_read(r.url):
                continue
            text = f"{r.title} {r.snippet}"
            session.add(CourseResult(profile_id=profile.id, gap=key, title=r.title[:300] or r.url, url=r.url[:1000],
                                     provider=webpolicy.host(r.url).removeprefix("www."), free=bool(_FREE.search(text)),
                                     deadline=_deadline(text, now.astimezone(ROME)), found_at=now))
        session.commit()  # senza risultati non si salva nulla: al prossimo clic si cerca di nuovo
        fresh = session.exec(select(CourseResult).where(CourseResult.profile_id == profile.id,
                                                        CourseResult.gap == key)).all()
    items = sorted(fresh, key=_rank) or [CourseResult(profile_id=profile.id, gap=key, title=c.name, url=c.url,
                                                      fallback=True) for c in courses_for(gap, town)]
    fallback = all(i.fallback for i in items) and bool(items)
    if fallback:
        notice = f"Nessun corso gratuito trovato in {region or 'Italia'}: ecco l'elenco generale" + (
            f". {notice}" if notice else "")
    return CoursesOut(items=[CourseItem(id=i.id, title=i.title, provider=i.provider, url=i.url, free=i.free,
                                        deadline=i.deadline, fallback=i.fallback,
                                        summary=i.summary) for i in items],
                      fallback=fallback, notice=notice, summary_tokens=ESTIMATE_TOKENS)
