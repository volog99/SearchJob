"""Scelte dell'utente sulle proposte di «Cerca con il sistema»: aggiunta alla libreria o scarto per 90 giorni.

Accettare registra solo la scelta: nulla si installa o si attiva da qui (spec Selezione rapida §4)."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, Session, SQLModel, select

DISMISS_DAYS = 90
Decision = Literal["accettata", "scartata"]


class CatalogDecision(SQLModel, table=True):
    __tablename__ = "catalog_decision"
    __table_args__ = (UniqueConstraint("owner_id", "tipo", "key", name="uq_catalog_decision_owner_tipo_key"),)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    tipo: str = Field(max_length=40)
    key: str = Field(max_length=500)  # fonte della proposta, o il nome se manca
    label: str = Field(max_length=300)
    data: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(max_length=12)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


def proposal_key(source: str | None, label: str) -> str:
    return ((source or "").strip() or label.strip())[:500]


def decide(session: Session, owner_id: uuid.UUID, tipo: str, proposal: dict[str, Any],
           status: Decision) -> CatalogDecision:
    """Registra la scelta; la stessa proposta scelta di nuovo aggiorna la riga esistente (ValueError se vuota)."""
    label = str(proposal.get("label") or "").strip()
    key = proposal_key(proposal.get("source"), label)
    if not key:
        raise ValueError("La proposta non ha nome né fonte")
    row = session.exec(select(CatalogDecision).where(CatalogDecision.owner_id == owner_id,
                                                     CatalogDecision.tipo == tipo, CatalogDecision.key == key)).first()
    row = row or CatalogDecision(owner_id=owner_id, tipo=tipo, key=key, label=label[:300] or key[:300])
    row.data, row.status, row.created_at = proposal, status, datetime.now(UTC)
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def dismissed_keys(session: Session, owner_id: uuid.UUID, tipo: str) -> set[str]:
    """Proposte scartate da meno di 90 giorni: non si ripresentano."""
    since = datetime.now(UTC) - timedelta(days=DISMISS_DAYS)
    rows = session.exec(select(CatalogDecision.key).where(
        CatalogDecision.owner_id == owner_id, CatalogDecision.tipo == tipo, CatalogDecision.status == "scartata",
        CatalogDecision.created_at >= since)).all()  # type: ignore[operator]
    return set(rows)
