"""Stima del costo di un pulsante AI prima del clic (lavori rimandati R2).

Il primo modello della catena decide: sul PC è gratis, in abbonamento è incluso; altrimenti la media delle ultime
chiamate riuscite del ruolo o, senza storico, il prezzo del catalogo per una risposta tipica.
"""

import uuid

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.ai import roles as roles_mod
from searchjob.ai import runner, subscription
from searchjob.ai.models import AiCall

TYPICAL_INPUT_TOKENS = 3000
HISTORY = 5


class Estimate(BaseModel):
    eur: float
    local: bool = False
    available: bool = True
    text: str


def cost_text(eur: float) -> str:
    if eur < 0.005:
        return "meno di 1 centesimo"
    if eur < 0.095:
        cents = round(eur * 100)
        return f"circa {cents} centesim{'o' if cents == 1 else 'i'}"
    return f"circa {eur:.2f} €".replace(".", ",")


def estimate(session: Session, role: str, user_id: uuid.UUID | None, calls: int = 1) -> Estimate:
    spec = roles_mod.load_role(role, runner.ROLES_DIR)
    chain = runner.model_chain(session, spec, None, user_id)
    if not chain:
        return Estimate(eur=0.0, available=False, text="AI non collegata")
    conn, model = chain[0]
    if runner.is_local(conn):
        return Estimate(eur=0.0, local=True, text="gratis, sul PC")
    if subscription.is_subscription(conn):
        return Estimate(eur=0.0, text="incluso nell'abbonamento")
    costs = session.exec(select(AiCall.cost_eur).where(AiCall.role == role, col(AiCall.ok).is_(True),
                                                       AiCall.cost_eur > 0)
                         .order_by(col(AiCall.created_at).desc()).limit(HISTORY)).all()
    single = (sum(costs) / len(costs)) if costs else runner.priced_cost(model, TYPICAL_INPUT_TOKENS, spec.max_tokens // 2)
    eur = round(single * max(1, calls), 4)
    return Estimate(eur=eur, text=cost_text(eur))
