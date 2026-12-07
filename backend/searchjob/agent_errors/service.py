"""Interfaccia pubblica degli errori degli agenti (spec Errori agenti §6): `record`, `active_rules`, `dev_errors`,
più le azioni della pagina (proposta del Correttore, applica, annulla, disattiva) e i riepiloghi."""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from searchjob.agent_errors import devlog
from searchjob.agent_errors.models import SEVERITIES, AgentError, RoleRule
from searchjob.agent_errors.rules import (
    RuleRejected,
    estimate_tokens,
    rules_block,
    validate_rule,
)
from searchjob.privacy.pseudonymize import PiiMap, pseudonymize

log = logging.getLogger(__name__)

KINDS_FILE = Path(__file__).parent / "data" / "kinds.yaml"
UNKNOWN_ROLE = "sconosciuto"
MAX_DETAIL = 300
KEEP_SAMPLES = 3
SERIOUS = ("grave", "critico")
DevError = devlog.DevError


@lru_cache
def kinds() -> dict[str, dict[str, Any]]:
    return yaml.safe_load(KINDS_FILE.read_text(encoding="utf-8")) or {}


def kind_label(kind: str) -> str:
    return (kinds().get(kind) or {}).get("titolo") or kind.replace("_", " ").capitalize()


def severity_rank(severity: str) -> int:
    return SEVERITIES.index(severity) if severity in SEVERITIES else 1


def _known(session: Session, profile_id: uuid.UUID | None) -> dict[str, str]:
    if profile_id is None:
        return {}
    from searchjob.ai.runner import (
        known_values,  # import ritardato: ai usa questo modulo
    )

    return known_values(session, profile_id)


def record(session: Session, role: str | None, kind: str, detail: str, *,
           profile_id: uuid.UUID | None = None) -> AgentError | None:
    """Registra un errore scoperto dall'app. Stesso ruolo e tipo = una voce con contatore; della descrizione si
    tiene solo il motivo, pseudonimizzato e accorciato (mai il testo intero di bozze, CV o annunci).
    Non fa mai fallire chi lo chiama: un guasto finisce nel log e la funzione restituisce None."""
    for _ in range(2):
        try:
            return _record(session, role, kind, detail, profile_id)
        except IntegrityError:  # stessa voce inserita in parallelo: al secondo giro la si rilegge e si conta
            session.rollback()
        except Exception:
            session.rollback()
            log.exception("Registrazione dell'errore %s non riuscita", kind)
            return None
    log.warning("Registrazione dell'errore %s non riuscita: voce contesa", kind)
    return None


def _find(session: Session, role: str, kind: str) -> AgentError | None:
    return session.exec(select(AgentError).where(AgentError.role == role, AgentError.kind == kind)).first()


def _record(session: Session, role: str | None, kind: str, detail: str,
            profile_id: uuid.UUID | None) -> AgentError:
    info = kinds().get(kind) or {}
    role = role or info.get("ruolo") or UNKNOWN_ROLE
    text = pseudonymize(" ".join((detail or "").split()), PiiMap(), _known(session, profile_id))[:MAX_DETAIL]
    now = datetime.now(UTC)
    err = _find(session, role, kind)
    if err is None:
        err = AgentError(role=role, kind=kind, severity=info.get("livello") or "medio", count=0, first_at=now)
    elif err.status == "risolto":  # la regola applicata non è bastata
        err.status, err.repeated_after_rule = "aperto", True
    err.count += 1
    err.last_at = now
    err.samples = ([*(err.samples or []), text] if text else list(err.samples or []))[-KEEP_SAMPLES:]
    session.add(err)
    session.commit()
    session.refresh(err)
    return err


def describe(violations: list[Any]) -> str:
    """Solo i tipi di violazione: il dettaglio ha aziende, ruoli e istituti dell'utente e il registro è globale."""
    return ", ".join(dict.fromkeys(getattr(v, "kind", "") or "altro" for v in violations))


def active_rules(session: Session, role: str) -> list[str]:
    return [r.text for r in session.exec(select(RoleRule).where(RoleRule.role == role, RoleRule.active)
                                         .order_by(col(RoleRule.created_at)))]


def dev_errors() -> list[DevError]:
    return devlog.read().errors


def _check_role(role: str) -> str:
    from searchjob.ai import runner
    from searchjob.ai.roles import list_roles

    if role not in list_roles(runner.ROLES_DIR):
        raise ValueError("Scegli un ruolo esistente prima di applicare la regola")
    return role


class AlreadyResolved(Exception):
    """L'errore ha già una regola applicata (doppio invio o due schede aperte)."""


def _all_known(session: Session) -> dict[str, str]:
    from searchjob.profiles.models import Profile

    return {f"{i}_{k}": v for i, pid in enumerate(session.exec(select(Profile.id)))
            for k, v in _known(session, pid).items()}


def _without_personal_data(session: Session, rule: str) -> str:
    """Le regole valgono per tutti i profili e vanno al cloud nelle istruzioni: niente dati di nessun profilo."""
    if pseudonymize(rule, PiiMap(), _all_known(session)) != rule:
        raise RuleRejected("La regola non può contenere dati personali (nomi, email, telefoni, indirizzi, "
                           "città, date di nascita, link dei profili)")
    return rule


def add_rule(session: Session, role: str, text: str, *, created_by: uuid.UUID | None,
             error: AgentError | None = None) -> RoleRule:
    rule = RoleRule(role=_check_role(role), text=_without_personal_data(session, validate_rule(text)),
                    created_by=created_by, agent_error_id=error.id if error else None)
    session.add(rule)
    session.commit()
    session.refresh(rule)
    return rule


def apply(session: Session, error: AgentError, text: str, *, created_by: uuid.UUID | None,
          role: str | None = None) -> RoleRule:
    if error.status == "risolto":
        raise AlreadyResolved("La regola per questo errore è già stata applicata")
    validate_rule(text)
    target = role or (error.role if error.role != UNKNOWN_ROLE else None)
    if not target:
        raise ValueError("Errore senza ruolo: scegli il ruolo a cui applicare la regola")
    rule = add_rule(session, target, text, created_by=created_by, error=error)
    error.status = "risolto"
    session.add(error)
    session.commit()
    session.refresh(error)
    return rule


def _reopen(session: Session, error_id: uuid.UUID | None) -> None:
    if error_id and (error := session.get(AgentError, error_id)):
        error.status, error.repeated_after_rule = "aperto", False
        session.add(error)


def cancel(session: Session, error: AgentError) -> AgentError:
    for rule in session.exec(select(RoleRule).where(RoleRule.agent_error_id == error.id, RoleRule.active)):
        rule.active = False
        session.add(rule)
    _reopen(session, error.id)
    session.commit()
    session.refresh(error)
    return error


def deactivate(session: Session, rule: RoleRule) -> RoleRule:
    rule.active = False
    session.add(rule)
    _reopen(session, rule.agent_error_id)
    session.commit()
    session.refresh(rule)
    return rule


def correttore_payload(session: Session, error: AgentError, rules: list[str] | None = None) -> dict[str, Any]:
    """Solo ruolo, tipo, descrizione, occorrenze e regole già attive: mai la scheda dell'utente."""
    return {"ruolo": error.role, "tipo": error.kind, "descrizione": kind_label(error.kind),
            "occorrenze": list(error.samples or [])[-KEEP_SAMPLES:],
            "regole_attive": active_rules(session, error.role) if rules is None else rules}


def _correttore_prompt() -> str:
    from searchjob.ai import runner
    from searchjob.ai.roles import load_role

    try:
        spec = load_role("correttore", runner.ROLES_DIR)
        return spec.system_prompt + "".join(spec.skills.values())
    except (OSError, KeyError):
        return ""


def propose_tokens(session: Session, error: AgentError, *, prompt: str | None = None,
                   rules: list[str] | None = None) -> int:
    """Stima del costo di «Proponi soluzione»: istruzioni del Correttore, dati inviati e risposta breve."""
    prompt = _correttore_prompt() if prompt is None else prompt
    return estimate_tokens(prompt + str(correttore_payload(session, error, rules))) + 150


@dataclass
class ErrorView:
    error: AgentError
    solution: str | None
    propose_tokens: int


def list_views(session: Session) -> list[ErrorView]:
    """Errori della pagina con soluzione e stima: le regole si leggono una volta sola (niente N+1)."""
    active = session.exec(select(RoleRule).where(col(RoleRule.active)).order_by(col(RoleRule.created_at))).all()
    by_role: dict[str, list[str]] = {}
    by_error: dict[uuid.UUID, str] = {}
    for r in active:
        by_role.setdefault(r.role, []).append(r.text)
        if r.agent_error_id:
            by_error[r.agent_error_id] = r.text  # in ordine di data: resta la più recente
    prompt = _correttore_prompt()
    return [ErrorView(e, by_error.get(e.id) or e.proposal,
                      propose_tokens(session, e, prompt=prompt, rules=by_role.get(e.role, [])))
            for e in list_errors(session)]


def propose(session: Session, error: AgentError, profile_id: uuid.UUID) -> AgentError:
    """Chiede una regola al Correttore (al clic, mai in automatico). La proposta resta salvata."""
    from searchjob.ai import runner

    out = runner.run_role("correttore", correttore_payload(session, error), profile_id=profile_id,
                          session=session, skills=["regola"])
    # run_role rimette i dati veri al posto dei segnaposto: la proposta si salva di nuovo pseudonimizzata, così le
    # protezioni la segnalano e un dato personale non diventa una regola inviata al cloud
    text = " ".join(str(out.get("regola") or "").split())[:1000]
    error.proposal = pseudonymize(text, PiiMap(), _all_known(session)) or None
    error.proposal_reason = str(out.get("motivo") or "")[:500] or None
    session.add(error)
    session.commit()
    session.refresh(error)
    return error


@dataclass
class RoleRules:
    role: str
    count: int
    tokens: int
    rules: list[RoleRule]


def rules_summary(session: Session) -> list[RoleRules]:
    by_role: dict[str, list[RoleRule]] = {}
    for rule in session.exec(select(RoleRule).where(RoleRule.active).order_by(col(RoleRule.created_at))):
        by_role.setdefault(rule.role, []).append(rule)
    return [RoleRules(role, len(rules), estimate_tokens(rules_block([r.text for r in rules])), rules)
            for role, rules in sorted(by_role.items())]


def solution(session: Session, error: AgentError) -> str | None:
    """La regola attiva di questo errore oppure la proposta; None se non c'è ancora."""
    rule = session.exec(select(RoleRule).where(RoleRule.agent_error_id == error.id, RoleRule.active)
                        .order_by(col(RoleRule.created_at).desc())).first()
    return rule.text if rule else error.proposal


def list_errors(session: Session) -> list[AgentError]:
    """Dal più banale al più grave; a parità di livello il più recente prima."""
    rows = list(session.exec(select(AgentError)))
    return sorted(rows, key=lambda e: (severity_rank(e.severity), -e.last_at.timestamp()))


def open_serious(session: Session) -> int:
    return len(session.exec(select(AgentError.id).where(AgentError.status == "aperto",
                                                        col(AgentError.severity).in_(SERIOUS))).all())


def latest(session: Session, limit: int) -> list[tuple[AgentError, str | None]]:
    """Ultimi errori con la soluzione (regola attiva o proposta), in una sola query: niente N+1 nella Dashboard."""
    rule = (select(RoleRule.text).where(RoleRule.agent_error_id == AgentError.id, col(RoleRule.active))
            .order_by(col(RoleRule.created_at).desc()).limit(1).correlate(AgentError).scalar_subquery())
    rows = session.exec(select(AgentError, rule).order_by(col(AgentError.last_at).desc()).limit(limit)).all()
    return [(error, text or error.proposal) for error, text in rows]
