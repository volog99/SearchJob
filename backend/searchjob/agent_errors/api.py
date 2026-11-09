"""API della pagina Errori (spec Errori agenti §5–§7). Lettura e proposta per chi ha accesso; applica, annulla e
disattiva solo per l'amministratore (le regole valgono per tutti i profili)."""

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session

from searchjob.agent_errors import devlog, service
from searchjob.agent_errors.models import AgentError, RoleRule
from searchjob.agent_errors.rules import MAX_RULE, RuleRejected, validate_rule
from searchjob.api.deps import AdminUser, CurrentUser, SessionDep
from searchjob.profiles.models import get_owned_profile

router = APIRouter(prefix="/agent-errors", tags=["agent_errors"])


class AgentErrorOut(BaseModel):
    id: uuid.UUID
    role: str
    kind: str
    kind_label: str
    severity: str
    status: str
    count: int
    first_at: datetime
    last_at: datetime
    samples: list[str]
    repeated_after_rule: bool
    proposal: str | None
    proposal_reason: str | None
    proposal_problem: str | None = None  # motivo per cui le protezioni rifiutano la proposta
    solution: str | None
    propose_tokens: int


class AgentErrorBadge(BaseModel):
    open_serious: int


class AgentErrorDevItem(BaseModel):
    number: int
    severity: str
    phase: str
    error: str
    rule: str


class AgentErrorDevOut(BaseModel):
    items: list[AgentErrorDevItem]
    warnings: list[str]
    missing: bool


class AgentErrorRuleOut(BaseModel):
    id: uuid.UUID
    text: str
    agent_error_id: uuid.UUID | None
    created_at: datetime


class AgentErrorRoleRules(BaseModel):
    role: str
    count: int
    tokens: int
    rules: list[AgentErrorRuleOut]


class AgentErrorApplyIn(BaseModel):
    text: str = Field(max_length=MAX_RULE * 2)
    role: str | None = None


def _problem(text: str | None) -> str | None:
    if not text:
        return None
    try:
        validate_rule(text)
    except RuleRejected as exc:
        return str(exc)
    return None


def _out(session: Session, err: AgentError, view: service.ErrorView | None = None) -> AgentErrorOut:
    view = view or service.ErrorView(err, service.solution(session, err), service.propose_tokens(session, err))
    return AgentErrorOut(
        id=err.id, role=err.role, kind=err.kind, kind_label=service.kind_label(err.kind), severity=err.severity,
        status=err.status, count=err.count, first_at=err.first_at, last_at=err.last_at,
        samples=list(err.samples or []), repeated_after_rule=err.repeated_after_rule, proposal=err.proposal,
        proposal_reason=err.proposal_reason, proposal_problem=_problem(err.proposal),
        solution=view.solution, propose_tokens=view.propose_tokens)


def _get(session: Session, error_id: uuid.UUID) -> AgentError:
    err = session.get(AgentError, error_id)
    if err is None:
        raise HTTPException(404, "Errore non trovato")
    return err


@router.get("", response_model=list[AgentErrorOut])
def list_agent_errors(session: SessionDep, _: CurrentUser) -> list[AgentErrorOut]:
    return [_out(session, v.error, v) for v in service.list_views(session)]


@router.get("/badge", response_model=AgentErrorBadge)
def agent_errors_badge(session: SessionDep, _: CurrentUser) -> AgentErrorBadge:
    return AgentErrorBadge(open_serious=service.open_serious(session))


@router.get("/dev", response_model=AgentErrorDevOut)
def list_dev_errors(_: CurrentUser) -> AgentErrorDevOut:
    log = devlog.read()
    items = sorted(log.errors, key=lambda e: (service.severity_rank(e.severity), e.number))
    return AgentErrorDevOut(items=[AgentErrorDevItem(**e.__dict__) for e in items], warnings=log.warnings,
                            missing=log.missing)


@router.get("/rules", response_model=list[AgentErrorRoleRules])
def list_role_rules(session: SessionDep, _: CurrentUser) -> list[AgentErrorRoleRules]:
    return [AgentErrorRoleRules(role=r.role, count=r.count, tokens=r.tokens, rules=[
        AgentErrorRuleOut(id=x.id, text=x.text, agent_error_id=x.agent_error_id, created_at=x.created_at)
        for x in r.rules]) for r in service.rules_summary(session)]


@router.post("/{error_id}/propose", response_model=AgentErrorOut)
def propose_rule(error_id: uuid.UUID, profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> AgentErrorOut:
    from searchjob.ai.runner import AllModelsFailed

    profile = get_owned_profile(session, user, profile_id)
    err = _get(session, error_id)
    try:
        err = service.propose(session, err, profile.id)
    except AllModelsFailed as exc:
        raise HTTPException(409, f"Proposta non disponibile: {exc}. Puoi scrivere la regola a mano") from None
    return _out(session, err)


@router.post("/{error_id}/apply", response_model=AgentErrorOut)
def apply_rule(error_id: uuid.UUID, body: AgentErrorApplyIn, session: SessionDep, user: AdminUser) -> AgentErrorOut:
    err = _get(session, error_id)
    try:
        service.apply(session, err, body.text, created_by=user.id, role=body.role)
    except service.AlreadyResolved as exc:  # doppio invio o due schede aperte
        raise HTTPException(409, str(exc)) from None
    except ValueError as exc:  # anche RuleRejected
        raise HTTPException(422, str(exc)) from None
    return _out(session, err)


@router.post("/{error_id}/cancel", response_model=AgentErrorOut)
def cancel_rule(error_id: uuid.UUID, session: SessionDep, _: AdminUser) -> AgentErrorOut:
    return _out(session, service.cancel(session, _get(session, error_id)))


@router.post("/rules/{rule_id}/deactivate", response_model=AgentErrorRuleOut)
def deactivate_rule(rule_id: uuid.UUID, session: SessionDep, _: AdminUser) -> AgentErrorRuleOut:
    rule = session.get(RoleRule, rule_id)
    if rule is None:
        raise HTTPException(404, "Regola non trovata")
    rule = service.deactivate(session, rule)
    return AgentErrorRuleOut(id=rule.id, text=rule.text, agent_error_id=rule.agent_error_id, created_at=rule.created_at)
