"""Calcolo delle sezioni della dashboard (spec Dashboard §3) con le interfacce pubbliche di jobs,
applications, insights e ai. Sola lettura, nessuna chiamata AI."""

from collections import Counter
from datetime import UTC, date, datetime, timedelta
from typing import Any

from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, col, select

from searchjob.agent_errors import service as agent_errors
from searchjob.ai import reserve
from searchjob.ai.models import AiCall
from searchjob.applications.models import Application
from searchjob.core import clock, keys
from searchjob.core.actor import actor
from searchjob.dashboard.keys import DashboardKeySummary, key_alerts, key_summaries
from searchjob.insights.metrics import outcome
from searchjob.jobs import min_score_for_vote, vote_from_score
from searchjob.jobs.models import Job, JobMatch, SearchRun, Source, is_listing
from searchjob.jobs.occupation import normalize_title
from searchjob.jobs.requirements import compare
from searchjob.profiles import Sheet
from searchjob.settings.keys import KeyOut, overview
from searchjob.settings.service import get_settings

TOP = 10
TOP_REQS = 3
TOP_JOBS = 5
TOP_ERRORS = 5


class Total(BaseModel):
    value: int
    change: int | None = None  # rispetto al periodo precedente di pari durata; None con «tutto»


class Totals(BaseModel):
    jobs: Total
    pertinent: Total
    applications: Total


class TodoItem(BaseModel):
    kind: str
    text: str
    link: str


class TopJob(BaseModel):
    job_id: Any
    title: str | None
    company: str | None
    score: int
    vote: int = 1  # voto 1-10 del punteggio (jobs.vote)


class TrendDay(BaseModel):
    day: date
    jobs: int
    pertinent: int
    applications: int


class Funnel(BaseModel):
    inviate: int
    risposte: int
    colloqui: int
    offerte: int


class RequirementShare(BaseModel):
    tipo: str
    valore: str
    pct: int
    status: str  # ok | missing | unknown


class OccupationRow(BaseModel):
    label: str
    count: int
    requirements: list[RequirementShare] = []


class Occupations(BaseModel):
    with_requirements: list[OccupationRow]
    without_requirements: list[OccupationRow]


class SystemStatus(BaseModel):
    last_search: datetime | None
    next_search: datetime | None
    tokens_month: int | None
    cost_month_eur: float | None


class DashboardErrorSummary(BaseModel):
    """Riquadro «Errori» (spec Errori agenti §5.1): agenti AI per ultima occorrenza, poi sviluppo."""
    source: str  # agenti | sviluppo
    id: str
    severity: str
    role: str
    description: str
    solution: str | None
    samples: list[str] = []
    last_at: datetime | None = None


class DashboardOut(BaseModel):
    days: int | None
    totals: Totals
    todo: list[TodoItem]
    top_jobs: list[TopJob]
    trend: list[TrendDay]
    funnel: Funnel
    occupations: Occupations
    system: SystemStatus
    errors: list[DashboardErrorSummary] = []
    keys: list[DashboardKeySummary] | None = None  # None = utente non amministratore (le chiavi sono sue)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _jobs(session: Session, profile: Any) -> list[tuple[Job, JobMatch | None]]:
    rows = session.exec(select(Job, JobMatch).outerjoin(JobMatch, col(JobMatch.job_id) == col(Job.id))
                        .where(Job.profile_id == profile.id, is_listing())).all()
    return [(j, m) for j, m in rows]  # una sola query, non una per annuncio


def _pertinent(match: JobMatch | None, threshold: int) -> bool:
    return bool(match) and match.score >= threshold and not match.excluded_reasons  # type: ignore[union-attr]


def _within(value: datetime | None, start: datetime | None, end: datetime) -> bool:
    return value is not None and (start is None or _aware(value) >= start) and _aware(value) < end


def _totals(jobs: list, apps: list[Application], threshold: int, start: datetime | None, end: datetime) -> dict[str, int]:
    in_period = [(j, m) for j, m in jobs if _within(j.created_at, start, end)]
    return {"jobs": len(in_period), "pertinent": sum(_pertinent(m, threshold) for _, m in in_period),
            "applications": sum(_within(a.sent_at, start, end) for a in apps)}


def _todo(session: Session, profile: Any, apps: list[Application], now: datetime, admin: bool,
          key_rows: list[KeyOut] | None = None) -> list[TodoItem]:
    items: list[TodoItem] = []
    for app in apps:
        job = session.get(Job, app.job_id)
        title = ((job.data or {}).get("title") if job else None) or "candidatura"
        if app.status == "serve_intervento":
            items.append(TodoItem(kind="intervento", link=f"/candidature?app={app.id}",
                                  text=f"Serve il tuo intervento: {title}" + (f" — {app.reason}" if app.reason else "")))
        if app.status == "anteprima":  # «Candidatura veloce» preparata: parte solo con «Conferma» (C0c)
            items.append(TodoItem(kind="da_inviare", link=f"/candidature?app={app.id}",
                                  text=f"Da inviare: {title} — rivedi e premi «Conferma»"))
        if app.followup_draft and not app.followup_sent_at and app.status == "inviata":
            items.append(TodoItem(kind="sollecito", text=f"Sollecito pronto da inviare: {title}",
                                  link=f"/candidature?app={app.id}"))
        if app.interview_at and now <= _aware(app.interview_at) <= now + timedelta(days=7):
            when = _aware(app.interview_at).astimezone(clock.ROME).strftime("%d/%m alle %H:%M")  # ora di Roma (regola 57)
            items.append(TodoItem(kind="colloquio", text=f"Colloquio il {when}: {title}", link=f"/candidature?app={app.id}"))
    for source in session.exec(select(Source).where(Source.profile_id == profile.id,
                                                    col(Source.status).in_(("errore", "da_aggiornare", "da_configurare")))):
        state = {"errore": "in errore", "da_configurare": "da configurare"}.get(source.status, "da aggiornare")
        link = (f"/settings/chiavi?servizio={source.kind}"  # manca la chiave: si apre «Aggiungi chiave»
                if source.status == "da_configurare" and source.kind in keys.services() else "/annunci")
        items.append(TodoItem(kind="fonte", text=f"Fonte «{source.name or source.kind}» {state}", link=link))
    # ruoli AI in riserva (spec Selezione rapida §7.4): una voce per ruolo, solo a chi può cambiare i modelli
    items += [TodoItem(kind="riserva", text=t, link="/settings/ai") for t in (reserve.notes(session) if admin else [])]
    items += [TodoItem(**alert.model_dump()) for alert in key_alerts(key_rows or [])]  # chiavi: solo amministratore
    from searchjob.obligations.service import (
        todo as obligation_todo,  # NASpI/ADI: 7, 1 e 0 giorni prima
    )

    items += [TodoItem(kind="obbligo", text=text, link=link) for text, link in obligation_todo(session, profile, now)]
    from searchjob.jobs.deadlines import (
        deadline_todo,  # annunci salvati in scadenza (spec otto funzioni §2.1)
    )

    items += [TodoItem(**d.model_dump()) for d in deadline_todo(session, profile, now, get_settings(session).deadline_days)]
    from searchjob.contacts.reminders import (
        due_today,  # rubrica: promemoria della giornata italiana
        recontact_due,  # CRM: «risentirsi ogni N settimane»
    )
    from searchjob.contacts.service import title as contact_title_of

    for reminder, contact_title in due_today(session, profile.id, now):
        items.append(TodoItem(kind="promemoria", text=f"{reminder.text or 'Promemoria'}: {contact_title}",
                              link=f"/contatti?c={reminder.contact_id}"))
    for contact, weeks in recontact_due(session, profile.id, now):
        every = "ogni settimana" if weeks == 1 else f"ogni {weeks} settimane"
        items.append(TodoItem(kind="risentirsi", text=f"Risentiti con {contact_title_of(contact)} ({every})",
                              link=f"/contatti?c={contact.id}"))
    from searchjob.companies.agency import (
        next_recall,
    )
    from searchjob.companies.agency import (
        today as agency_today,  # agenzie: il richiamo scade a giornata italiana
    )
    from searchjob.companies.models import AgencyEnrollment, Company

    for row, name in session.exec(select(AgencyEnrollment, Company.name)
                                  .join(Company, col(Company.id) == col(AgencyEnrollment.company_id))
                                  .where(AgencyEnrollment.profile_id == profile.id)).all():
        due = next_recall(row)
        if due and due <= agency_today(now):
            items.append(TodoItem(kind="agenzia", text=f"Richiama l'agenzia {name} (ogni {row.recall_every_days} giorni)",
                                  link=f"/aziende?c={row.company_id}"))
    return items


def _occupations(jobs: list, sheet: Sheet) -> Occupations:
    groups_with: dict[str, list[list[dict]]] = {}
    groups_without: Counter[str] = Counter()
    for job, match in jobs:
        label = job.occupation_label or normalize_title((job.data or {}).get("title")) or "senza titolo"
        reqs = [r for r in ((match.requirements if match and match.requirements else None) or job.requirements or [])
                if isinstance(r, dict) and r.get("valore")]
        mandatory = [r for r in reqs if r.get("obbligatorio", True)]
        if job.no_requirements or not mandatory:
            groups_without[label] += 1
        else:
            groups_with.setdefault(label, []).append(mandatory)
    with_rows = []
    for label, lists in sorted(groups_with.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:TOP]:
        counts: Counter[tuple[str, str]] = Counter()
        sample: dict[tuple[str, str], dict] = {}
        for reqs in lists:
            for key in {(str(r["tipo"]), str(r["valore"]).lower()) for r in reqs}:
                counts[key] += 1
                sample.setdefault(key, next(r for r in reqs if (str(r["tipo"]), str(r["valore"]).lower()) == key))
        shares = [RequirementShare(tipo=k[0], valore=str(sample[k]["valore"]), pct=round(n * 100 / len(lists)),
                                   status=compare(sample[k], sheet)) for k, n in counts.most_common(TOP_REQS)]
        with_rows.append(OccupationRow(label=label, count=len(lists), requirements=shares))
    without = [OccupationRow(label=label, count=n) for label, n in groups_without.most_common(TOP)]
    return Occupations(with_requirements=with_rows, without_requirements=without)


def _system(session: Session, profile: Any, now: datetime) -> SystemStatus:
    run = session.exec(select(SearchRun).where(SearchRun.profile_id == profile.id)
                       .order_by(col(SearchRun.started_at).desc())).first()
    every = timedelta(hours=get_settings(session).search_every_hours)
    month = clock.month_start(now)
    try:
        tokens, cost = session.exec(select(func.coalesce(func.sum(AiCall.input_tokens + AiCall.output_tokens), 0),
                                           func.coalesce(func.sum(AiCall.cost_eur), 0.0))
                                    .where(AiCall.created_at >= month, AiCall.profile_id == profile.id)).one()
    except Exception:  # noqa: BLE001 - registro non disponibile: la sezione mostra «n.d.»
        tokens, cost = None, None
    return SystemStatus(last_search=run.finished_at or run.started_at if run else None,
                        next_search=_aware(run.started_at) + every if run else None,
                        tokens_month=int(tokens) if tokens is not None else None,
                        cost_month_eur=round(float(cost), 2) if cost else None)


def _trend(jobs: list, apps: list[Application], threshold: int, now: datetime, span: int) -> list[TrendDay]:
    """Un solo passaggio sugli annunci: conteggi per giorno, poi gli ultimi `span` giorni."""
    counts: dict[date, Counter] = {}
    for job, match in jobs:
        if job.created_at and _aware(job.created_at) < now:
            c = counts.setdefault(_aware(job.created_at).date(), Counter())
            c["jobs"] += 1
            c["pertinent"] += _pertinent(match, threshold)
    for app in apps:
        if app.sent_at and _aware(app.sent_at) < now:
            counts.setdefault(_aware(app.sent_at).date(), Counter())["applications"] += 1
    days = [(now - timedelta(days=i)).date() for i in range(span - 1, -1, -1)]
    return [TrendDay(day=d, jobs=counts.get(d, Counter())["jobs"], pertinent=counts.get(d, Counter())["pertinent"],
                     applications=counts.get(d, Counter())["applications"]) for d in days]


def _errors(session: Session) -> list[DashboardErrorSummary]:
    out = [DashboardErrorSummary(source="agenti", id=str(e.id), severity=e.severity, role=e.role,
                                 description=agent_errors.kind_label(e.kind), solution=solution,
                                 samples=list(e.samples or []), last_at=e.last_at)
           for e, solution in agent_errors.latest(session, TOP_ERRORS)]
    if len(out) < TOP_ERRORS:
        dev = sorted(agent_errors.dev_errors(), key=lambda x: -x.number)[:TOP_ERRORS - len(out)]
        out += [DashboardErrorSummary(source="sviluppo", id=str(x.number), severity=x.severity, role="Sviluppo",
                                      description=x.error, solution=x.rule) for x in dev]
    return out


def dashboard(session: Session, profile: Any, *, days: int | None, pertinent_only: bool,
              now: datetime | None = None, admin: bool = False) -> DashboardOut:
    now = now or datetime.now(UTC)
    threshold = min_score_for_vote(get_settings(session).score_threshold)
    jobs = _jobs(session, profile)
    apps = list(session.exec(select(Application).where(Application.profile_id == profile.id)))
    start = now - timedelta(days=days) if days else None
    current = _totals(jobs, apps, threshold, start, now)
    previous = _totals(jobs, apps, threshold, start - timedelta(days=days), start) if days and start else None
    totals = Totals(**{k: Total(value=v, change=(v - previous[k]) if previous else None) for k, v in current.items()})
    first = min((_aware(j.created_at) for j, _ in jobs), default=now)
    span = days or max(1, min(365, (now.date() - first.date()).days + 1))
    trend = _trend(jobs, apps, threshold, now, span)
    sent = [a for a in apps if _within(a.sent_at, start, now)]
    results = [outcome(session, a, now) for a in sent]
    funnel = Funnel(inviate=len(sent), risposte=sum(r.replied for r in results),
                    colloqui=sum(r.interview for r in results), offerte=sum(a.status == "offerta" for a in sent))
    applied = {a.job_id for a in apps}
    top = sorted([(j, m) for j, m in jobs if _pertinent(m, threshold) and m and m.status == "nuovo"
                  and j.id not in applied], key=lambda x: -x[1].score)[:TOP_JOBS]  # type: ignore[union-attr]
    period_jobs = [(j, m) for j, m in jobs if _within(j.created_at, start, now)
                   and (not pertinent_only or _pertinent(m, threshold))]
    key_rows = overview(session, now, viewer=actor() or profile.owner_id) if admin else []  # letto una volta sola
    return DashboardOut(
        days=days, totals=totals, todo=_todo(session, profile, apps, now, admin, key_rows), trend=trend, funnel=funnel,
        top_jobs=[TopJob(job_id=j.id, title=(j.data or {}).get("title"), company=(j.data or {}).get("company"),
                         score=m.score, vote=vote_from_score(m.score)) for j, m in top],  # type: ignore[union-attr]
        occupations=_occupations(period_jobs, Sheet.model_validate(profile.sheet or {})),
        system=_system(session, profile, now), errors=_errors(session),
        keys=key_summaries(session, now, rows=key_rows) if admin else None)
