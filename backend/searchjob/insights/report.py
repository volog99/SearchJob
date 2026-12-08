"""Rapporto «Andamento della ricerca» (spec funzioni prima del collaudo §2.9): conti in locale, senza token.

Contratto: `report(session, profile, start, end) -> AndamentoReport`, per il periodo [start, end). Ogni riquadro senza dati ha
in `reason` il perché. `pay`, `skills`, `concorsi` e `capo_minutes` non vanno mai a un'AI: il testo dei consigli
(tappa T10b) parte da una lista consentita di campi, costruita per nome."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.affinity.service import SkillDemand, SkillDemandView, demand_view
from searchjob.ai.models import AiCall
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core.itdates import ROME
from searchjob.courses import saved_courses
from searchjob.insights.metrics import (
    GroupRate,
    group_rates,
    outcome,
    sent_applications,
)
from searchjob.jobs import compatible_concorsi
from searchjob.jobs.models import Job, JobMatch, is_listing
from searchjob.offers.models import OfferDetails
from searchjob.offers.service import ReferenceOut, ReferencePay, reference_for

__all__ = ["AndamentoReport", "ReferenceOut", "ReferencePay", "SkillDemand", "SkillDemandView", "report"]

REPORT_GROUPS = ("fonte", "canale", "voto", "variante")
STOP_EVENTS = ("serve_intervento", "pronta", "invio_non_riuscito")  # gli eventi che accompagnano una fermata
TOP_SKILLS = 5
TOP_CONCORSI = 5
COURSES_PER_SKILL = 3


class AndamentoSection(BaseModel):
    reason: str | None = None  # perché il riquadro non ha dati


class AndamentoStep(BaseModel):
    key: str
    count: int
    conversion: float | None = None  # sul passo precedente


class AndamentoFunnel(AndamentoSection):
    steps: list[AndamentoStep]
    note: str = "per periodo, non per coorte"


class AndamentoAuto(AndamentoSection):
    da_solo: int = 0
    capo: int = 0
    non_noto: int = 0  # inviate prima che SearchJob registrasse chi invia
    stops: dict[str, int] = {}  # candidature ferme nel periodo, per `stop_code`


class AndamentoCapoMinutes(AndamentoSection):
    average: float | None = None  # minuti nell'app, stima per difetto
    applications: int = 0  # inviate su cui si fa la media


class AndamentoWeek(BaseModel):
    week: date  # il lunedì
    eur: float


class AndamentoAiCost(AndamentoSection):
    total_eur: float = 0.0
    weeks: list[AndamentoWeek] = []
    by_role: dict[str, float] = {}
    per_sent: float | None = None
    # chiamate senza profilo, a parte. `AiCall` non ne registra il proprietario: è il totale dell'installazione
    unassigned_eur: float = 0.0


class AndamentoPayRow(BaseModel):
    application_id: uuid.UUID
    ral: float
    reference: ReferencePay | None = None
    message: str | None = None  # perché il riferimento manca


class AndamentoPay(AndamentoSection):
    items: list[AndamentoPayRow] = []


class AndamentoCourse(BaseModel):
    title: str
    url: str


class AndamentoMissingSkill(BaseModel):
    label: str
    count: int
    courses: list[AndamentoCourse] = []


class AndamentoSkills(AndamentoSection):
    items: list[AndamentoMissingSkill] = []


class AndamentoConcorso(BaseModel):
    title: str
    deadline: date | None = None


class AndamentoConcorsi(AndamentoSection):
    items: list[AndamentoConcorso] = []


class AndamentoReport(BaseModel):
    start: datetime
    end: datetime
    funnel: AndamentoFunnel
    groups: dict[str, list[GroupRate]]
    auto: AndamentoAuto
    capo_minutes: AndamentoCapoMinutes
    ai_cost: AndamentoAiCost
    pay: AndamentoPay
    skills: AndamentoSkills
    concorsi: AndamentoConcorsi


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _funnel(session: Session, profile: Any, start: datetime, end: datetime, sent: list[Application]) -> AndamentoFunnel:
    found = list(session.exec(select(Job.id).where(Job.profile_id == profile.id, is_listing(),
                                                   col(Job.created_at) >= start, col(Job.created_at) < end)))
    matched = set(session.exec(select(JobMatch.job_id).join(Job, col(Job.id) == col(JobMatch.job_id))
                               .where(JobMatch.profile_id == profile.id, col(Job.created_at) >= start,
                                      col(Job.created_at) < end)))
    results = [outcome(session, a, end) for a in sent]
    counts = [("trovati", len(found)), ("analizzati", len(matched & set(found))), ("candidati", len(sent)),
              ("risposte", sum(r.replied for r in results)), ("colloqui", sum(r.interview for r in results)),
              ("offerte", sum(a.status == "offerta" for a in sent))]
    previous = [0, *(n for _, n in counts)]
    steps = [AndamentoStep(key=k, count=n, conversion=round(n / before, 3) if before else None)
             for (k, n), before in zip(counts, previous, strict=False)]
    return AndamentoFunnel(steps=steps, reason=None if found or sent else "Nessun annuncio e nessun invio nel periodo.")


def _auto(session: Session, profile: Any, start: datetime, end: datetime, sent: list[Application]) -> AndamentoAuto:
    stopped = list(session.exec(select(Application).where(Application.profile_id == profile.id,
                                                          col(Application.stop_code) != None)))  # noqa: E711
    when: dict[uuid.UUID, datetime] = {}  # l'ultima fermata di ogni candidatura
    if stopped:
        for event in session.exec(select(ApplicationEvent).where(
                col(ApplicationEvent.application_id).in_([a.id for a in stopped]),
                col(ApplicationEvent.kind).in_(STOP_EVENTS)).order_by(col(ApplicationEvent.created_at))):
            when[event.application_id] = event.created_at
    stops: dict[str, int] = {}
    for app in stopped:
        if start <= _aware(when.get(app.id, app.created_at)) < end:
            stops[str(app.stop_code)] = stops.get(str(app.stop_code), 0) + 1
    return AndamentoAuto(da_solo=sum(a.sent_by == "da_solo" for a in sent), capo=sum(a.sent_by == "capo" for a in sent),
                non_noto=sum(a.sent_by is None for a in sent), stops=dict(sorted(stops.items())),
                reason=None if sent or stops else "Nessun invio e nessuna fermata nel periodo.")


def _capo_minutes(sent: list[Application]) -> AndamentoCapoMinutes:
    # le candidature di prima (chi ha inviato non è noto, nessun secondo) non erano misurate: non valgono zero
    measured = [a for a in sent if a.sent_by is not None or a.capo_seconds]
    if not any(a.capo_seconds for a in measured):
        return AndamentoCapoMinutes(reason="Non ho ancora misurato tempo sulle candidature inviate nel periodo.")
    return AndamentoCapoMinutes(average=round(sum(a.capo_seconds for a in measured) / len(measured) / 60, 1),
                       applications=len(measured))


def _ai_cost(session: Session, profile: Any, start: datetime, end: datetime, sent: int) -> AndamentoAiCost:
    calls = session.exec(select(AiCall.profile_id, AiCall.role, AiCall.cost_eur, AiCall.created_at).where(
        (col(AiCall.profile_id) == profile.id) | (col(AiCall.profile_id) == None),  # noqa: E711
        col(AiCall.created_at) >= start, col(AiCall.created_at) < end))
    weeks: dict[date, float] = {}
    roles: dict[str, float] = {}
    total = unassigned = 0.0
    own = 0
    for owner, role, cost, created in calls:
        if owner is None:
            unassigned += cost
            continue
        day = _aware(created).astimezone(ROME).date()
        monday = day - timedelta(days=day.weekday())
        weeks[monday] = weeks.get(monday, 0.0) + cost
        roles[role] = roles.get(role, 0.0) + cost
        total += cost
        own += 1
    return AndamentoAiCost(total_eur=round(total, 4), weeks=[AndamentoWeek(week=w, eur=round(v, 4)) for w, v in sorted(weeks.items())],
                  by_role={r: round(v, 4) for r, v in sorted(roles.items())},
                  per_sent=round(total / sent, 4) if sent and own else None, unassigned_eur=round(unassigned, 4),
                  reason=None if own else "Nessuna chiamata AI per questo profilo nel periodo.")


def _pay(session: Session, sent: list[Application]) -> AndamentoPay:
    items = []
    for app in sent:
        offer = session.get(OfferDetails, app.id)
        if offer is None or not offer.ral:
            continue
        out = reference_for(session, app)
        items.append(AndamentoPayRow(application_id=app.id, ral=offer.ral, reference=out.reference, message=out.message))
    return AndamentoPay(items=items, reason=None if items else
               "Nessuna offerta con la RAL tra le candidature inviate nel periodo.")


def _skills(session: Session, profile: Any, now: datetime) -> AndamentoSkills:
    view = demand_view(session, profile)
    missing = [s for s in view.items if not s.have][:TOP_SKILLS]
    items = []
    for skill in missing:
        shown = saved_courses(session, profile, skill.course_query, now)
        items.append(AndamentoMissingSkill(label=skill.label, count=skill.count,
                                  courses=[AndamentoCourse(title=c.title, url=c.url) for c in shown[:COURSES_PER_SKILL]]))
    return AndamentoSkills(items=items, reason=None if items else
                  view.message or "Nessuna competenza mancante trovata negli annunci.")


def _concorsi(session: Session, profile: Any) -> AndamentoConcorsi:
    """I compatibili (tutti i requisiti a posto, domande aperte), già in ordine di scadenza."""
    rows = compatible_concorsi(session, profile)[:TOP_CONCORSI]
    items = [AndamentoConcorso(title=r.titolo or r.ente or "Concorso senza titolo",
                      deadline=date.fromisoformat(r.scadenza[:10]) if _is_day(r.scadenza) else None) for r in rows]
    return AndamentoConcorsi(items=items, reason=None if items else
                    "Nessun concorso aperto con tutti i requisiti verificati sulla tua scheda.")


def _is_day(raw: str | None) -> bool:
    try:
        date.fromisoformat((raw or "")[:10])
    except ValueError:
        return False
    return True


def digest_report(session: Session, profile: Any, start: datetime, end: datetime) -> AndamentoReport:
    """Solo imbuto e gruppi (il riepilogo settimanale non usa altro): niente RAL, competenze, concorsi né rete."""
    sent = sent_applications(session, profile, start, end)
    return AndamentoReport(
        start=start, end=end, funnel=_funnel(session, profile, start, end, sent),
        groups={by: group_rates(session, profile, by, start, until=end, now=end) for by in REPORT_GROUPS},
        auto=AndamentoAuto(), capo_minutes=AndamentoCapoMinutes(), ai_cost=AndamentoAiCost(), pay=AndamentoPay(),
        skills=AndamentoSkills(), concorsi=AndamentoConcorsi())


def report(session: Session, profile: Any, start: datetime, end: datetime) -> AndamentoReport:
    sent = sent_applications(session, profile, start, end)
    return AndamentoReport(
        start=start, end=end, funnel=_funnel(session, profile, start, end, sent),
        groups={by: group_rates(session, profile, by, start, until=end, now=end) for by in REPORT_GROUPS},
        auto=_auto(session, profile, start, end, sent), capo_minutes=_capo_minutes(sent),
        ai_cost=_ai_cost(session, profile, start, end, len(sent)), pay=_pay(session, sent),
        skills=_skills(session, profile, end), concorsi=_concorsi(session, profile))
