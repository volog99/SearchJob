"""Riquadro «Chiavi API» della Dashboard (spec Verifica chiavi §7.1, Selezione rapida §6.5).

Riusa il riepilogo delle Impostazioni (poche query fisse, regola 61): nessuna chiamata ai servizi.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel
from sqlmodel import Session

from searchjob.settings.keys import KeyBalance, overview


class DashboardKeySummary(BaseModel):
    id: uuid.UUID
    label: str
    service_name: str
    balance: KeyBalance  # source None = saldo sconosciuto
    input_tokens: int = 0  # mese corrente (ora di Roma)
    output_tokens: int = 0


def key_summaries(session: Session, now: datetime | None = None,
                  viewer: uuid.UUID | None = None) -> list[DashboardKeySummary]:
    """`viewer`: chi guarda; l'abbonamento di un altro amministratore non compare."""
    return [DashboardKeySummary(id=k.id, label=k.label, service_name=k.service_name, balance=k.balance,
                                input_tokens=k.usage.month.input_tokens, output_tokens=k.usage.month.output_tokens)
            for k in overview(session, now, viewer=viewer)]
