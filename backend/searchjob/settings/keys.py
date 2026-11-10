"""Riepilogo delle chiavi API (spec Selezione rapida §6.4-6.5): stato, offerte, saldo e uso del mese.

Poche query fisse per tutte le chiavi (regola 61): mai una query per riga.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy import and_, case, func
from sqlmodel import Session, col, select

from searchjob.ai import runner, subscription
from searchjob.ai.models import AiCall, ProviderConnection
from searchjob.catalog.files import load_yaml
from searchjob.core import clock, keys
from searchjob.core.keys_models import KeyCheck, KeyStatus, KeyUsage


class KeyBalance(BaseModel):
    value: float | None = None
    unit: str | None = None
    limit: float | None = None
    source: Literal["servizio", "stima", "gratis"] | None = None
    since: datetime | None = None
    below_zero: bool = False  # stima sotto zero: «controlla nella console»
    low: bool = False  # sotto la soglia d'avviso


class KeyUsagePeriod(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    requests: int = 0
    calls: int = 0
    cost_eur: float = 0.0
    unpriced_calls: int = 0  # chiamate a modelli senza prezzo nel catalogo: stima incompleta


class KeyUsageOut(BaseModel):
    month: KeyUsagePeriod
    total: KeyUsagePeriod


class KeyOut(BaseModel):
    id: uuid.UUID
    kind: Literal["ai", "servizio"]
    service: str
    service_name: str
    group: str  # "ai" | "annunci" | "aziende"
    label: str
    position: int = 0
    local: bool = False
    console: str | None = None
    base_url: str | None = None
    ok: bool | None = None
    reason: str | None = None
    checked_at: datetime | None = None
    offers: list[dict[str, Any]] = []
    balance: KeyBalance
    usage: KeyUsageOut
    credit_loaded_eur: float | None = None
    credit_loaded_at: datetime | None = None
    monthly_budget_eur: float | None = None
    alert_below: float | None = None
    subscription: bool = False  # abbonamento (uso personale, costo 0)
    terms: str | None = None  # pagina dei termini d'uso dell'abbonamento


def _aware(value: datetime | None) -> datetime | None:
    return value.replace(tzinfo=UTC) if value and value.tzinfo is None else value


def merge_offers(old: list[dict[str, Any]], new: list[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    """Unisce l'elenco salvato con quello nuovo: «nuovo» per chi compare, «non più disponibile» per una verifica."""
    stamp = now.isoformat()
    before = {o["id"]: o for o in old if o.get("id")}
    out = []
    for item in new:
        prev = before.get(item["id"])
        out.append({**item, "first_seen": prev.get("first_seen", stamp) if prev else stamp, "last_seen": stamp,
                    "new": prev is None and bool(before), "missing": False})
    seen = {o["id"] for o in new}
    out += [{**o, "ok": False, "new": False, "missing": True} for o in old
            if o.get("id") not in seen and not o.get("missing")]  # già segnato una volta: si toglie
    return out


def save_check(session: Session, key_ref: uuid.UUID | str, check: KeyCheck, now: datetime | None = None) -> KeyStatus:
    """Salva l'esito di una verifica (con l'elenco offerto) per la chiave."""
    now = now or datetime.now(UTC)
    row = session.get(KeyStatus, str(key_ref)) or KeyStatus(key_ref=str(key_ref))
    row.ok, row.reason, row.checked_at = check.ok, check.reason, now
    if check.ok is not None:  # servizio non raggiungibile: l'elenco salvato resta com'è
        row.offers = merge_offers(list(row.offers or []), check.offers, now)
    if check.credit is not None:
        row.credit, row.credit_limit, row.credit_unit = check.credit, check.credit_limit, check.credit_unit
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def _ai_usage(session: Session, start: datetime) -> dict[uuid.UUID, dict[str, Any]]:
    end = clock.month_start(start + timedelta(days=32))  # inizio del mese dopo (ora di Roma)
    in_month = and_(col(AiCall.created_at) >= start, col(AiCall.created_at) < end)
    loaded = and_(col(ProviderConnection.credit_loaded_at).is_not(None),
                  col(AiCall.created_at) >= col(ProviderConnection.credit_loaded_at))

    def month(expr: Any) -> Any:
        return func.coalesce(func.sum(case((in_month, expr), else_=0)), 0)

    q = (select(AiCall.connection_id, month(AiCall.input_tokens), month(AiCall.output_tokens), month(1),
                month(AiCall.cost_eur), func.coalesce(func.sum(AiCall.input_tokens), 0),
                func.coalesce(func.sum(AiCall.output_tokens), 0), func.count(),
                func.coalesce(func.sum(AiCall.cost_eur), 0.0),
                func.coalesce(func.sum(case((loaded, AiCall.cost_eur), else_=0)), 0.0))
         .join(ProviderConnection, col(ProviderConnection.id) == col(AiCall.connection_id))
         .group_by(col(AiCall.connection_id)))
    out = {}
    for cid, m_in, m_out, m_calls, m_cost, t_in, t_out, t_calls, t_cost, since in session.exec(q).all():  # type: ignore[call-overload]
        out[cid] = {"month": KeyUsagePeriod(input_tokens=m_in, output_tokens=m_out, calls=m_calls,
                                            cost_eur=round(float(m_cost), 4)),
                    "total": KeyUsagePeriod(input_tokens=t_in, output_tokens=t_out, calls=t_calls,
                                            cost_eur=round(float(t_cost), 4)),
                    "spent_since_credit": float(since)}
    unpriced = (select(AiCall.connection_id, AiCall.model, func.count())
                .where(in_month, (col(AiCall.input_tokens) + col(AiCall.output_tokens)) > 0)
                .group_by(col(AiCall.connection_id), col(AiCall.model)))
    for cid, model, n in session.exec(unpriced).all():  # type: ignore[call-overload]
        if cid in out and not runner.priced(model):
            out[cid]["month"].unpriced_calls += n
    return out


def _service_usage(session: Session, month: str) -> dict[uuid.UUID, KeyUsageOut]:
    q = select(KeyUsage.key_id, func.sum(case((col(KeyUsage.month) == month, KeyUsage.requests), else_=0)),
               func.sum(KeyUsage.requests)).group_by(col(KeyUsage.key_id))
    return {kid: KeyUsageOut(month=KeyUsagePeriod(requests=m), total=KeyUsagePeriod(requests=t))
            for kid, m, t in session.exec(q).all()}  # type: ignore[call-overload]


def _balance(status: KeyStatus | None, *, local: bool = False, loaded: float | None = None,
             loaded_at: datetime | None = None, spent: float = 0.0) -> KeyBalance:
    alert = status.alert_below if status else None
    if local:
        return KeyBalance(source="gratis")
    if status and status.credit is not None:
        bal = KeyBalance(value=status.credit, unit=status.credit_unit, limit=status.credit_limit, source="servizio",
                         since=_aware(status.checked_at))
    elif loaded is not None:
        value = round(loaded - spent, 2)
        bal = KeyBalance(value=max(value, 0.0), unit="EUR", source="stima", since=_aware(loaded_at),
                         below_zero=value < 0)
    else:
        return KeyBalance()
    bal.low = alert is not None and bal.value is not None and bal.value < alert
    return bal


def _untested(meta: dict[str, Any]) -> list[dict[str, Any]]:
    return [{"id": s["id"], "label": s.get("nome") or s["id"], "kind": "servizio", "ok": None}
            for s in meta.get("servizi") or [] if s.get("id")]


def overview(session: Session, now: datetime | None = None, viewer: uuid.UUID | None = None) -> list[KeyOut]:
    """Tutte le chiavi (AI e no), mai i segreti. Mese corrente secondo l'ora di Roma.

    Con `viewer` l'abbonamento di un altro utente non compare (uso personale)."""
    providers, services = load_yaml("providers.yaml"), keys.services()
    statuses = {s.key_ref: s for s in session.exec(select(KeyStatus)).all()}
    ai_usage = _ai_usage(session, clock.month_start(now))
    svc_usage = _service_usage(session, clock.month_key(now))
    empty = KeyUsageOut(month=KeyUsagePeriod(), total=KeyUsagePeriod())
    out: list[KeyOut] = []
    conns = session.exec(select(ProviderConnection).order_by(col(ProviderConnection.created_at))).all()
    if viewer is not None:
        conns = [c for c in conns if subscription.allowed(c, viewer)]
    for i, c in enumerate(conns):
        st, use = statuses.get(str(c.id)), ai_usage.get(c.id, {})
        local = runner.is_local(c)
        meta = providers.get(c.provider) or {}
        out.append(KeyOut(
            id=c.id, kind="ai", service=c.provider, service_name=meta.get("nome") or c.provider, group="ai",
            label=c.label, position=i, local=local, console=meta.get("console"), base_url=c.base_url,
            ok=st.ok if st else None, reason=st.reason if st else None,
            checked_at=_aware(st.checked_at) if st else None, offers=list(st.offers or []) if st else [],
            balance=_balance(st, local=local, loaded=c.credit_loaded_eur, loaded_at=c.credit_loaded_at,
                             spent=use.get("spent_since_credit", 0.0)),
            usage=KeyUsageOut(month=use["month"].model_copy(update={"unpriced_calls": 0}) if local else use["month"],
                              total=use["total"]) if use else empty,
            credit_loaded_eur=c.credit_loaded_eur, credit_loaded_at=_aware(c.credit_loaded_at),
            monthly_budget_eur=c.monthly_budget_eur, alert_below=st.alert_below if st else None,
            subscription=subscription.is_subscription(c), terms=meta.get("termini")))
    for k in keys.list_keys(session):
        st, meta = statuses.get(str(k.id)), services.get(k.service) or {}
        out.append(KeyOut(
            id=k.id, kind="servizio", service=k.service, service_name=meta.get("nome") or k.service,
            group=meta.get("gruppo") or "annunci", label=k.label, position=k.position, console=meta.get("console"),
            ok=st.ok if st else None, reason=st.reason if st else None,
            checked_at=_aware(st.checked_at) if st else None,
            offers=list(st.offers) if st and st.offers else _untested(meta),  # «da provare»
            balance=_balance(st), usage=svc_usage.get(k.id, empty), alert_below=st.alert_below if st else None))
    return out
