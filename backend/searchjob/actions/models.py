"""Registro delle azioni: che cosa ha chiesto l'utente e se è successo. Solo in locale, 30 giorni."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(UTC)


class ActionLog(SQLModel, table=True):
    __tablename__ = "action_log"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID | None = Field(default=None, foreign_key="user.id", index=True, ondelete="CASCADE")
    profile_id: uuid.UUID | None = Field(default=None, foreign_key="profile.id", ondelete="CASCADE")
    action: str = Field(max_length=120)  # nome leggibile: «Avvia ricerca»
    endpoint: str = Field(max_length=200)  # «POST /profiles/{id}/search», senza valori
    outcome: str = Field(max_length=16, index=True)  # ok | errore | esito_mancato
    http_status: int | None = None
    message: str | None = Field(default=None, max_length=500)  # pseudonimizzato, senza segreti
    task_id: uuid.UUID | None = Field(default=None, index=True)
    seen: bool = False  # l'avviso è già stato mostrato o ignorato
    investigation: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))  # esito dell'indagine
    at: datetime = Field(default_factory=_now, index=True)
