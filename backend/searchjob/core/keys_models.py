"""Tabelle delle chiavi API (spec Selezione rapida §6.4-6.5): chiavi non AI, esito delle verifiche, uso."""

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel
from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(UTC)


class ServiceKey(SQLModel, table=True):
    """Chiave di un servizio non AI (Adzuna, Tavily…). Le chiavi AI restano `ProviderConnection`."""

    __tablename__ = "service_key"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    service: str = Field(max_length=40, index=True)
    label: str = Field(max_length=80)
    position: int = 0
    created_at: datetime = Field(default_factory=_now)


class KeyStatus(SQLModel, table=True):
    """Ultima verifica di una chiave (AI o no): esito, credito e ciò che offre. Mai il segreto."""

    __tablename__ = "key_status"
    key_ref: str = Field(primary_key=True, max_length=40)  # id della ServiceKey o della ProviderConnection
    ok: bool | None = None  # None = non verificabile ora (servizio non raggiungibile)
    reason: str | None = Field(default=None, max_length=200)
    credit: float | None = None
    credit_limit: float | None = None
    credit_unit: str | None = Field(default=None, max_length=20)  # "EUR", "USD", "ricerche"…
    offers: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    checked_at: datetime | None = None
    alert_below: float | None = None


class KeyUsage(SQLModel, table=True):
    """Richieste del mese fatte con una chiave non AI (mese di Roma, «AAAA-MM»)."""

    __tablename__ = "key_usage"
    key_id: uuid.UUID = Field(primary_key=True)
    month: str = Field(primary_key=True, max_length=7)
    requests: int = 0


class KeyCheck(BaseModel):
    """Esito di una verifica: mai il segreto né l'indirizzo chiamato nei messaggi."""

    ok: bool | None
    reason: str | None = None
    offers: list[dict[str, Any]] = []
    credit: float | None = None
    credit_limit: float | None = None
    credit_unit: str | None = None
    would_use: list[dict[str, Any]] = []  # per ruolo, il modello che SearchJob sceglierebbe (solo verifica)
