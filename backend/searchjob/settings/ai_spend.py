"""Spesa AI del mese per provider con il tetto (spec R0 F54): la barra di stato e il Pannello la mostrano.

La spesa è la somma di `AiCall.cost_eur` del mese di Roma; il tetto è la somma dei budget mensili dei collegamenti
(`ProviderConnection.monthly_budget_eur`). L'abbonamento e i modelli sul PC costano 0 e non hanno tetto. La paga
l'utente al fornitore: SearchJob non la addebita."""

import calendar
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel
from sqlalchemy import func
from sqlmodel import Session, col, select

from searchjob.ai.models import AiCall, ProviderConnection
from searchjob.core import clock

MONTHS = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
          "novembre", "dicembre")


class SpendRow(BaseModel):
    connection_id: str
    label: str
    provider: str
    spent_eur: float
    cap_eur: float | None


class SpendOut(BaseModel):
    month: str  # «2026-12»
    month_name: str  # «dicembre»
    spent_eur: float  # tutta la spesa del mese
    capped_eur: float = 0.0  # la parte dei collegamenti con un tetto: l'unica confrontabile con `cap_eur`
    uncapped_eur: float = 0.0  # la parte senza tetto: non entra nella barra né nel ritmo
    cap_eur: float | None  # somma dei tetti dei provider; vuoto se nessuno ne ha uno
    percent_of_cap: float | None
    pace_percent: float  # quanta parte del mese è passata
    under_pace: bool | None  # vero se la spesa è sotto il ritmo del mese; vuoto senza tetto
    per_provider: list[SpendRow]


def ai_spend(session: Session, now: datetime | None = None,
             visible: Callable[[ProviderConnection], bool] | None = None) -> SpendOut:
    """`visible` decide quali collegamenti vede chi chiede (la rotta nasconde gli abbonamenti degli altri utenti; le
    chiavi API sono comuni all'installazione)."""
    start = clock.month_start(now)
    end = clock.month_start(start + timedelta(days=32))  # inizio del mese dopo (ora di Roma)
    local = (now or datetime.now(UTC)).astimezone(clock.ROME)
    days = calendar.monthrange(local.year, local.month)[1]
    pace = round(100 * (local.day - 1 + local.hour / 24) / days, 1)
    spent = dict(session.exec(  # type: ignore[call-overload]
        select(AiCall.connection_id, func.coalesce(func.sum(AiCall.cost_eur), 0.0))
        .where(col(AiCall.created_at) >= start, col(AiCall.created_at) < end)
        .group_by(col(AiCall.connection_id))).all())
    rows = []
    for conn in session.exec(select(ProviderConnection).order_by(col(ProviderConnection.created_at))).all():
        if visible is not None and not visible(conn):
            continue
        paid = conn.kind == "api"
        cost = round(float(spent.get(conn.id, 0.0)), 4)
        rows.append(SpendRow(connection_id=str(conn.id), label=conn.label, provider=conn.provider, spent_eur=cost,
                             cap_eur=conn.monthly_budget_eur if paid and conn.monthly_budget_eur else None))
    capped = [r for r in rows if r.cap_eur]  # la percentuale confronta solo spesa e tetti degli stessi collegamenti
    in_cap = round(sum(r.spent_eur for r in capped), 2)
    uncapped = round(sum(r.spent_eur for r in rows if not r.cap_eur), 2)
    total = round(in_cap + uncapped, 2)
    cap = round(sum(r.cap_eur or 0 for r in capped), 2) if capped else None
    percent = round(100 * in_cap / cap, 1) if cap else None
    return SpendOut(month=f"{local.year}-{local.month:02d}", month_name=MONTHS[local.month - 1], spent_eur=total,
                    capped_eur=in_cap, uncapped_eur=uncapped,
                    cap_eur=cap, percent_of_cap=percent, pace_percent=pace,
                    under_pace=None if percent is None else percent <= pace, per_provider=rows)
