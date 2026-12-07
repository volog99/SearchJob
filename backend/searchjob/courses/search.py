"""Ricerca di corsi per una lacuna (spec Corsi gratuiti §2 e funzioni utili §2.8): al clic (o, per le proposte,
una volta a settimana se acceso), senza AI.

Alla ricerca web vanno solo la lacuna e la regione. Estrazione con regole; risultati salvati 30 giorni."""

import re
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import quote_plus

from pydantic import BaseModel
from sqlmodel import Session, col, delete, select

from searchjob.core.itdates import ROME, future_dates
from searchjob.courses.extract import facts
from searchjob.courses.models import CourseResult
from searchjob.courses.score import Context, score
from searchjob.courses.summary import ESTIMATE_TOKENS
from searchjob.jobs import webpolicy
from searchjob.jobs.geo import region_of
from searchjob.jobs.learning import courses_for
from searchjob.jobs.limits import blocked_portals
from searchjob.jobs.websearch import SearchBackend, get_backend
from searchjob.profiles import Preferences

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
    price_eur: float | None = None
    hours: int | None = None
    mode: str | None = None  # online | presenza | misto
    place: str | None = None
    certificate: str | None = None
    kind: str = "lacuna"  # lacuna | proposta
    score: float = 0.5
    parts: dict[str, float] = {}  # le voci del punteggio, da 0 a 1


class SearchLink(BaseModel):
    """Portale che non si legge in automatico: solo un link già compilato."""

    name: str
    url: str
    gap: str = ""  # la competenza cercata


class CoursesOut(BaseModel):
    items: list[CourseItem]
    fallback: bool = False
    notice: str | None = None
    summary_tokens: int = 0  # tetto di token per «Riassumi con l'AI» (mostrato prima del clic)
    links: list[SearchLink] = []
    hidden: int = 0  # corsi nascosti dalle preferenze


def _town(profile: Any) -> str | None:
    location = ((profile.sheet or {}).get("basics") or {}).get("location") or {}
    return Preferences.model_validate(profile.preferences or {}).zone or location.get("city")


def queries_for(gap: str, region: str | None, free_only: bool = False) -> list[str]:
    """I gratuiti e finanziati si cercano sempre; senza «Solo gratuiti» anche tutti gli altri."""
    free = f'corso gratuito {gap} {region or "Italia"} GOL OR "finanziato" OR "Regione"'
    return [free] if free_only else [free, f'corso {gap} {region or "Italia"} "certificato" OR "qualifica"']


def key_of(gap: str) -> str:
    """La competenza come si salva: minuscola e senza spazi doppi."""
    return " ".join(gap.lower().split())[:120]


def hidden_notice(hidden: int) -> str | None:
    return f"Nascosti per le tue preferenze: {hidden}" if hidden else None


def links_for(gap: str) -> list[SearchLink]:
    return [SearchLink(name=p["nome"], url=p["ricerca"].format(q=quote_plus(gap)), gap=gap)
            for p in blocked_portals()["solo_link"]]


def aware(when: datetime) -> datetime:
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def _deadline(text: str, now: datetime) -> date | None:
    for pos, when in future_dates(text.lower(), now):
        if _DEADLINE_NEAR.search(text[max(0, pos - 40):pos].lower()):
            return when.date()
    return None


def _preferred(provider: str | None) -> bool:
    return any(re.search(p, provider or "") for p in _PREFERRED)


def present(profile: Any, rows: list[CourseResult], missing: tuple[str, ...],
            now: datetime) -> tuple[list[CourseItem], int]:
    """Filtri delle preferenze, scadenze e ordine per punteggio; il secondo valore conta i corsi nascosti."""
    prefs = Preferences.model_validate(profile.preferences or {})
    ctx = Context(today=now.astimezone(ROME).date(), town=_town(profile), radius_km=prefs.radius_km, missing=missing)
    budget = prefs.courses_budget_eur
    shown: list[CourseItem] = []
    hidden = 0
    for row in rows:
        item = CourseItem.model_validate(row.model_dump())
        result = score(item, ctx)
        if result.excluded:
            continue
        over = budget is not None and item.price_eur is not None and item.price_eur > budget
        if not item.free and (prefs.courses_free_only or over):
            hidden += 1
            continue
        item.score, item.parts = result.total, result.parts
        shown.append(item)
    shown.sort(key=lambda i: (-i.score, not _preferred(i.provider)))
    return shown, hidden


def search(session: Session, profile: Any, gap: str, *, backend: SearchBackend | None = None,
           now: datetime | None = None, kind: str = "lacuna", max_age: timedelta = KEEP,
           missing: tuple[str, ...] = ()) -> CoursesOut:
    now = now or datetime.now(UTC)
    key = key_of(gap)
    town = _town(profile)
    region = region_of(town)
    notices = [] if town else ["Comune della scheda mancante: ricerca nazionale"]
    free_only = bool(Preferences.model_validate(profile.preferences or {}).courses_free_only)
    where = (CourseResult.profile_id == profile.id, CourseResult.gap == key)
    rows = session.exec(select(CourseResult).where(*where)).all()
    # una ricerca solo tra i gratuiti non vale quando il filtro permette anche quelli a pagamento
    fresh = [r for r in rows if aware(r.found_at) > now - max_age and (r.broad or free_only)]
    if not fresh:
        summaries = {r.url: r.summary for r in rows if r.summary}  # già pagati
        engine = backend or get_backend()
        results = [r for q in queries_for(gap, region, free_only) for r in engine.search(q, max_results=10)]
        found, seen = [], set()
        for r in results:
            if r.url[:1000] in seen or webpolicy.never_read(r.url):
                continue
            text = f"{r.title} {r.snippet}"
            url = r.url[:1000]
            seen.add(url)
            found.append(CourseResult(
                profile_id=profile.id, gap=key, title=r.title[:300] or url, url=url,
                provider=webpolicy.host(r.url).removeprefix("www."), free=bool(_FREE.search(text)),
                deadline=_deadline(text, now.astimezone(ROME)), found_at=now, kind=kind, broad=not free_only,
                summary=summaries.get(url), **facts(text).model_dump()))
        if found:  # senza risultati resta ciò che c'era: al prossimo clic si cerca di nuovo
            session.exec(delete(CourseResult).where(col(CourseResult.profile_id) == profile.id,  # type: ignore[call-overload]
                                                    col(CourseResult.gap) == key))
            session.add_all(found)
            session.commit()
            fresh = session.exec(select(CourseResult).where(*where)).all()
    elif kind == "proposta" and any(r.kind != kind for r in fresh):
        for row in fresh:
            row.kind = kind
            session.add(row)
        session.commit()
    items, hidden = present(profile, list(fresh), missing or (gap,), now)
    if note := hidden_notice(hidden):
        notices.insert(0, note)
    fallback = False
    if not items:
        items = [CourseItem(title=c.name, url=c.url, fallback=True, kind=kind) for c in courses_for(gap, town)]
        fallback = bool(items)
        if fallback:
            notices.insert(0, f"Nessun corso trovato in {region or 'Italia'}: ecco l'elenco generale")
    return CoursesOut(items=items, fallback=fallback, notice=". ".join(notices) or None,
                      summary_tokens=ESTIMATE_TOKENS, links=links_for(gap), hidden=hidden)
