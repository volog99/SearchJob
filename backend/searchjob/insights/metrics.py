"""Misure per gruppo (spec Analisi dei risultati §2), in locale e senza token.

Tre tassi separati: qualsiasi risposta (anche rifiuto), risposta positiva (colloquio, documenti o
informazioni), colloquio; più il tempo medio di risposta. Una candidatura senza esito da meno di 30 giorni
è ancora in attesa e non conta; dopo 30 giorni conta come «nessuna risposta». Lo stato corretto a mano
dall'utente prevale sulle risposte lette."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import cache
from pathlib import Path
from statistics import quantiles
from typing import Any
from zoneinfo import ZoneInfo

import yaml  # type: ignore[import-untyped]
from sqlmodel import Session, col, select

from searchjob.applications.models import Application, ApplicationEvent
from searchjob.jobs import vote_from_score
from searchjob.jobs.geo import distance_km
from searchjob.jobs.models import Job, JobMatch
from searchjob.profiles import Sheet

WAIT_DAYS = 30
MIN_MEASURES = 3  # tempi di risposta per dare mediana e p75
POSITIVE_STATUS = {"colloquio", "offerta"}
REPLY_STATUS = {"risposta", "colloquio", "rifiutata", "offerta"}
CHANNELS = {"email": "email", "form": "modulo", "portale": "portale", "manual": "a mano"}
ROME = ZoneInfo("Europe/Rome")
DAYS = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]


@dataclass
class Outcome:
    replied: bool
    positive: bool
    interview: bool
    reply_days: float | None
    counted: bool  # False: ancora in attesa (meno di 30 giorni, nessuna risposta)


@dataclass
class GroupRate:
    key: str
    n: int
    any_rate: float
    positive_rate: float
    interview_rate: float
    avg_reply_days: float | None
    median_days: float | None = None  # mediana e p75 solo con almeno MIN_MEASURES tempi (idea di
    p75_days: float | None = None  # career-ops `funnel-velocity`, MIT)


@cache
def soglie() -> dict[str, Any]:
    """Soglie di «Andamento» e delle proposte: `data/soglie.yaml` è l'unica fonte."""
    return dict(yaml.safe_load((Path(__file__).parent / "data" / "soglie.yaml").read_text(encoding="utf-8")))


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def outcome(session: Session, app: Application, now: datetime, *, within: timedelta | None = None) -> Outcome:
    events = list(session.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id)
                               .order_by(col(ApplicationEvent.created_at))))
    replies = [e for e in events if e.kind.startswith("risposta_") and e.kind != "risposta_conferma"]
    if within is not None and app.sent_at:  # coorti: solo le risposte arrivate entro `within` dall'invio
        limit = _aware(app.sent_at) + within
        replies = [e for e in replies if _aware(e.created_at) <= limit]
    kinds = {e.kind for e in replies}
    if app.status_manual and within is None:  # la correzione dell'utente prevale (ma non ha una data)
        replied, positive = app.status in REPLY_STATUS, app.status in POSITIVE_STATUS
        interview = app.status in POSITIVE_STATUS
    else:
        status = app.status if within is None else ""  # lo stato di oggi non dice quando è arrivato
        replied = bool(replies) or status in REPLY_STATUS
        positive = bool(kinds & {"risposta_colloquio", "risposta_documenti"}) or status in POSITIVE_STATUS
        interview = "risposta_colloquio" in kinds or status in POSITIVE_STATUS or (
            within is None and app.interview_at is not None)
    sent = _aware(app.sent_at) if app.sent_at else None
    days = None
    if replies and sent:
        days = (_aware(replies[0].created_at) - sent).total_seconds() / 86400
    counted = replied or (sent is not None and now - sent >= timedelta(days=WAIT_DAYS))
    return Outcome(replied, positive, interview, days, counted)


def _band(score: int | None) -> str:
    if score is None:
        return "n.d."
    return "90+" if score >= 90 else "80–89" if score >= 80 else "70–79" if score >= 70 else "sotto 70"


def _local(value: datetime) -> datetime:
    return _aware(value).astimezone(ROME)  # giorni e fasce in ora italiana


def _hour(sent: datetime) -> str:
    h = sent.hour
    return "mattina" if 6 <= h < 12 else "pomeriggio" if 12 <= h < 18 else "sera" if 18 <= h < 24 else "notte"


def _distance(job: Job, profile: Any) -> str:
    city = Sheet.model_validate(profile.sheet or {}).basics.location.city
    km = distance_km((job.data or {}).get("comune") or (job.data or {}).get("location"), city)
    if km is None:
        return "n.d."
    return "entro 10 km" if km <= 10 else "10–25 km" if km <= 25 else "25–50 km" if km <= 50 else "oltre 50 km"


def _age(job: Job, sent: datetime) -> str:
    posted = (job.data or {}).get("posted_at")
    try:
        days = (sent.date() - date.fromisoformat(str(posted)[:10])).days
    except (TypeError, ValueError):
        return "n.d."
    return "0–7 giorni" if days <= 7 else "8–30 giorni" if days <= 30 else "oltre 30 giorni"


def _source(session: Session, app: Application, job: Job) -> str:
    if app.kind != "spontaneous":
        return job.source
    from searchjob.companies.models import Company, Outreach

    out = session.get(Outreach, app.outreach_id) if app.outreach_id else None
    company = session.get(Company, out.company_id) if out else None
    return "spontanea" + (f" · {company.found_by[0]}" if company and company.found_by else "")


Key = Callable[[Session, Any, Application, Job], str]
GROUPS: dict[str, Key] = {
    "fonte": lambda s, p, a, j: _source(s, a, j),
    "canale": lambda s, p, a, j: CHANNELS.get(a.channel, a.channel),
    "punteggio": lambda s, p, a, j: _band(m.score if (m := s.get(JobMatch, j.id)) else None),
    "voto": lambda s, p, a, j: f"voto {vote_from_score(m.score)}" if (m := s.get(JobMatch, j.id)) else "n.d.",
    "variante": lambda s, p, a, j: _variant(s, a),
    "giorno": lambda s, p, a, j: DAYS[_local(a.sent_at).weekday()] if a.sent_at else "n.d.",
    "fascia_oraria": lambda s, p, a, j: _hour(_local(a.sent_at)) if a.sent_at else "n.d.",
    "distanza": lambda s, p, a, j: _distance(j, p),
    "settore": lambda s, p, a, j: str((j.data or {}).get("sector") or (j.data or {}).get("settore") or "n.d."),
    "contratto": lambda s, p, a, j: str((j.data or {}).get("contract") or "n.d."),
    "tipo": lambda s, p, a, j: "spontanea" if a.kind == "spontaneous" else "annuncio",
    "eta_annuncio": lambda s, p, a, j: _age(j, _aware(a.sent_at)) if a.sent_at else "n.d.",
}


def _variant(session: Session, app: Application) -> str:
    """Variante di CV e lettera (esperimenti): «nessuna» finché non c'è un esperimento."""
    try:
        from searchjob.insights.models import ApplicationVariant
    except ImportError:
        return "nessuna"
    row = session.get(ApplicationVariant, app.id)
    return f"{row.experiment}: {row.variant}" if row and not row.overridden else "nessuna"


def sent_applications(session: Session, profile: Any, since: datetime | None,
                      until: datetime | None = None) -> list[Application]:
    query = select(Application).where(Application.profile_id == profile.id, Application.sent_at != None)  # noqa: E711
    if since is not None:
        query = query.where(Application.sent_at >= since)  # type: ignore[operator]
    if until is not None:
        query = query.where(Application.sent_at < until)  # type: ignore[operator]
    return list(session.exec(query))


def quartiles(times: list[float]) -> tuple[float | None, float | None]:
    if len(times) < MIN_MEASURES:
        return None, None
    _, median, p75 = quantiles(times, n=4, method="inclusive")
    return round(median, 1), round(p75, 1)


def group_rates(session: Session, profile: Any, by: str, since: datetime | None, *,
                until: datetime | None = None, now: datetime | None = None) -> list[GroupRate]:
    now = now or datetime.now(UTC)
    key_of = GROUPS[by]
    buckets: dict[str, list[Outcome]] = {}
    for app in sent_applications(session, profile, since, until):
        job = session.get(Job, app.job_id)
        result = outcome(session, app, now)
        if job is None or not result.counted:
            continue
        buckets.setdefault(key_of(session, profile, app, job), []).append(result)
    rates = []
    for key, items in buckets.items():
        n = len(items)
        times = [o.reply_days for o in items if o.reply_days is not None]
        rates.append(GroupRate(key, n, round(sum(o.replied for o in items) / n, 3),
                               round(sum(o.positive for o in items) / n, 3),
                               round(sum(o.interview for o in items) / n, 3),
                               round(sum(times) / len(times), 1) if times else None, *quartiles(times)))
    return sorted(rates, key=lambda r: (-r.n, r.key))
