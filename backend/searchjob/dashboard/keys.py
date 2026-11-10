"""Riquadro «Chiavi API» della Dashboard (spec Verifica chiavi §7.1, Selezione rapida §6.5).

Riusa il riepilogo delle Impostazioni (poche query fisse, regola 61): nessuna chiamata ai servizi.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel
from sqlmodel import Session

from searchjob.settings.keys import KeyBalance, KeyOut, overview


class DashboardKeySummary(BaseModel):
    id: uuid.UUID
    label: str
    service_name: str
    balance: KeyBalance  # source None = saldo sconosciuto
    input_tokens: int = 0  # mese corrente (ora di Roma)
    output_tokens: int = 0


class KeyAlert(BaseModel):
    kind: str = "chiave"
    text: str
    link: str = "/settings/chiavi"


def key_alerts(rows: list[KeyOut]) -> list[KeyAlert]:
    """Avvisi per «Da fare oggi» (spec Verifica chiavi §6) dall'ultimo stato salvato: chiave che non funziona più
    (compresa la quota esaurita) e credito sotto la soglia scelta. «Non raggiungibile» non è colpa della chiave."""
    out = []
    for k in rows:
        name = f"«{k.label}» ({k.service_name})"
        if k.ok is False:
            out.append(KeyAlert(text=f"La chiave {name} non funziona più: {k.reason or 'motivo sconosciuto'}"))
        elif k.balance.low and k.balance.value is not None:
            unit = f" {k.balance.unit}" if k.balance.unit else ""
            out.append(KeyAlert(text=f"Credito basso sulla chiave {name}: {k.balance.value:g}{unit}"))
    return out


def key_summaries(session: Session, now: datetime | None = None, viewer: uuid.UUID | None = None,
                  rows: list[KeyOut] | None = None) -> list[DashboardKeySummary]:
    """`viewer`: chi guarda; l'abbonamento di un altro amministratore non compare. `rows`: riepilogo già letto."""
    return [DashboardKeySummary(id=k.id, label=k.label, service_name=k.service_name, balance=k.balance,
                                input_tokens=k.usage.month.input_tokens, output_tokens=k.usage.month.output_tokens)
            for k in (rows if rows is not None else overview(session, now, viewer=viewer))]
