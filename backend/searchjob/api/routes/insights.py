"""Risultati: misure per gruppo, esperimenti e proposte (spec Analisi dei risultati §5)."""

import uuid
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlmodel import col, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.insights import advice
from searchjob.insights.compare import AndamentoComparison, compare
from searchjob.insights.experiments import active_experiment, catalog, counts
from searchjob.insights.metrics import GROUPS, group_rates, outcome, sent_applications
from searchjob.insights.models import Experiment, InsightProposal
from searchjob.insights.proposals import apply, generate, ignore, revert
from searchjob.insights.report import AndamentoReport, report
from searchjob.insights.stats import decide
from searchjob.jobs import vote_distribution
from searchjob.jobs.models import Job, JobMatch, is_listing
from searchjob.profiles.models import get_owned_profile
from searchjob.settings.service import get_settings

router = APIRouter(tags=["insights"])


class InsightGroupRate(BaseModel):
    key: str
    n: int
    any_rate: float
    positive_rate: float
    interview_rate: float
    avg_reply_days: float | None
    sufficient: bool


class InsightExperiment(BaseModel):
    key: str
    nome: str
    status: str
    result: str | None
    a: dict[str, Any]
    b: dict[str, Any]
    verdict: str


class InsightFunnel(BaseModel):
    inviate: int
    risposte: int
    positive: int
    colloqui: int
    offerte: int


class InsightsOut(BaseModel):
    funnel: InsightFunnel
    groups: list[InsightGroupRate]
    experiments: list[InsightExperiment]
    vote_distribution: list[int] = [0] * 10  # annunci per voto, dal voto 1 al 10 (F7)


@router.get("/profiles/{profile_id}/insights", response_model=InsightsOut)
def insights(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
             by: Literal[tuple(GROUPS)] = "fonte", days: int | None = None) -> InsightsOut:  # type: ignore[valid-type]
    profile = get_owned_profile(session, user, profile_id)
    since = datetime.now(UTC) - timedelta(days=days) if days else None
    cfg = get_settings(session)
    groups = [InsightGroupRate(**asdict(r), sufficient=r.n >= cfg.exp_min_n)
              for r in group_rates(session, profile, by, since)]
    active = active_experiment(session, create=False)
    experiments = []
    for exp in catalog():
        row = session.get(Experiment, exp.key)
        if row is None and (active is None or active.key != exp.key):
            continue
        c = counts(session, profile, exp.key, datetime.now(UTC))
        experiments.append(InsightExperiment(
            key=exp.key, nome=exp.nome, status=row.status if row else "active", result=row.result if row else None,
            a={"label": exp.variants["A"].label, "positive": c["A"][0], "n": c["A"][1]},
            b={"label": exp.variants["B"].label, "positive": c["B"][0], "n": c["B"][1]},
            verdict=decide(c["A"], c["B"], cfg.exp_min_n, cfg.exp_threshold / 100, cfg.exp_cap)))
    now = datetime.now(UTC)
    apps = sent_applications(session, profile, since)
    results = [outcome(session, a, now) for a in apps]
    funnel = InsightFunnel(inviate=len(apps), risposte=sum(r.replied for r in results),
                           positive=sum(r.positive for r in results), colloqui=sum(r.interview for r in results),
                           offerte=sum(a.status == "offerta" for a in apps))
    scores = list(session.exec(select(JobMatch.score).join(Job, col(Job.id) == col(JobMatch.job_id))
                               .where(JobMatch.profile_id == profile.id, is_listing())))
    return InsightsOut(funnel=funnel, groups=groups, experiments=experiments,
                       vote_distribution=vote_distribution(scores))


@router.get("/profiles/{profile_id}/insights/proposals", response_model=list[InsightProposal])
def proposals(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[InsightProposal]:
    profile = get_owned_profile(session, user, profile_id)
    generate(session, profile)
    return list(session.exec(select(InsightProposal).where(InsightProposal.profile_id == profile.id,
                                                           col(InsightProposal.status).in_(("new", "applied")))
                             .order_by(col(InsightProposal.created_at).desc())))


GLOBAL_KINDS = {"soglia", "variante", "fascia"}  # toccano AppSettings, condivise da tutti


@router.post("/insights/proposals/{proposal_id}/{action}", response_model=InsightProposal)
def act(proposal_id: uuid.UUID, action: Literal["apply", "ignore", "revert"], session: SessionDep,
        user: CurrentUser) -> InsightProposal:
    proposal = session.get(InsightProposal, proposal_id)
    if proposal is None:
        raise HTTPException(404, "Proposta non trovata")
    get_owned_profile(session, user, proposal.profile_id)
    if proposal.kind in GLOBAL_KINDS and action != "ignore" and not user.is_superuser:
        raise HTTPException(403, "Cambia un'impostazione di tutti i profili: serve un amministratore")
    if action == "apply" and proposal.status != "new":
        raise HTTPException(409, "Proposta già applicata o ignorata")
    if action == "apply" and not apply(session, proposal):
        raise HTTPException(409, "La proposta riguarda un elemento che non esiste più: scartata")
    if action == "ignore":
        ignore(session, proposal)
    if action == "revert" and not revert(session, proposal):
        raise HTTPException(409, "Si può annullare solo una proposta applicata")
    session.refresh(proposal)
    return proposal


class AndamentoOut(BaseModel):
    report: AndamentoReport
    compare: AndamentoComparison
    consigli: list[str]  # testo a modello, riempito sul PC: aprire la pagina non costa token


class AndamentoText(BaseModel):
    consigli: list[str]
    da_ai: bool


def _andamento(session: SessionDep, profile: Any, days: int) -> tuple[AndamentoReport, list[advice.Consiglio]]:
    now = datetime.now(UTC)
    data = report(session, profile, now - timedelta(days=days), now)
    return data, advice.advise(session, profile, data)


@router.get("/profiles/{profile_id}/andamento", response_model=AndamentoOut)
def andamento(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
              days: Annotated[int, Query(ge=14, le=730)] = 90) -> AndamentoOut:
    profile = get_owned_profile(session, user, profile_id)
    data, found = _andamento(session, profile, days)
    return AndamentoOut(report=data, compare=compare(session, profile, data.end),
                        consigli=[advice.fill(c.text, data) for c in found])


@router.post("/profiles/{profile_id}/andamento/testo", response_model=AndamentoText)
def andamento_text(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                   days: Annotated[int, Query(ge=14, le=730)] = 90) -> AndamentoText:
    """Solo al clic: l'AI riscrive i consigli già decisi."""
    profile = get_owned_profile(session, user, profile_id)
    data, found = _andamento(session, profile, days)
    lines, from_ai = advice.write(session, profile, data, found)
    return AndamentoText(consigli=lines, da_ai=from_ai)

