"""Stima del costo di un pulsante AI prima del clic (lavori rimandati R2).

Il primo modello della catena decide: sul PC è gratis, in abbonamento è incluso; altrimenti la media delle ultime
chiamate riuscite del ruolo o, senza storico, il prezzo del catalogo per una risposta tipica.
"""

import uuid

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.ai import roles as roles_mod
from searchjob.ai import runner, subscription
from searchjob.ai.models import AiCall, ProviderConnection

TYPICAL_INPUT_TOKENS = 3000
HISTORY = 5


class Estimate(BaseModel):
    eur: float
    local: bool = False
    available: bool = True
    text: str
    provider: str | None = None  # collegamento del primo modello che lavorerà (nome dato dall'utente)
    model: str | None = None
    choice_pending: bool = False  # ruolo liberato senza la scelta iniziale: per ora solo sul PC (Provider AI liberi §6)


def cost_text(eur: float) -> str:
    if eur < 0.005:
        return "meno di 1 centesimo"
    if eur < 0.095:
        cents = round(eur * 100)
        return f"circa {cents} centesim{'o' if cents == 1 else 'i'}"
    return f"circa {eur:.2f} €".replace(".", ",")


def estimate(session: Session, role: str, user_id: uuid.UUID | None, calls: int = 1) -> Estimate:
    spec = roles_mod.load_role(role, runner.ROLES_DIR)
    chain = runner.role_chain(session, spec, None, user_id)  # la catena vera: il Lettore di foto senza scelta è sul PC
    pending = runner.still_local(session, role)
    if not chain:  # il Lettore di foto con solo modelli in cloud e la scelta da fare: lo si dice
        held = pending and runner.first_choice.held_on_pc(session, role) and runner.model_chain(session, spec, None,
                                                                                                user_id)
        text = f"Scegli con quale AI leggere {runner.first_choice.READS[role]}" if held else "AI non collegata"
        return Estimate(eur=0.0, available=False, text=text, choice_pending=pending)
    conn, model = chain[0]
    out = _priced(session, spec, conn, model, calls)
    out.provider, out.model, out.choice_pending = conn.label, model, pending
    return out


def _priced(session: Session, spec: roles_mod.RoleSpec, conn: ProviderConnection, model: str,
            calls: int) -> Estimate:
    if runner.is_local(conn):
        return Estimate(eur=0.0, local=True, text="gratis, sul PC")
    if subscription.is_subscription(conn):
        return Estimate(eur=0.0, text="incluso nell'abbonamento")
    costs = session.exec(select(AiCall.cost_eur).where(AiCall.role == spec.name, col(AiCall.ok).is_(True),
                                                       AiCall.cost_eur > 0)
                         .order_by(col(AiCall.created_at).desc()).limit(HISTORY)).all()
    single = (sum(costs) / len(costs)) if costs else runner.priced_cost(model, TYPICAL_INPUT_TOKENS, spec.max_tokens // 2)
    eur = round(single * max(1, calls), 4)
    return Estimate(eur=eur, text=cost_text(eur))
