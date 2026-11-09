"""Esperimenti A/B sulle candidature (spec Analisi dei risultati §8)."""

import uuid
from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class Experiment(SQLModel, table=True):
    key: str = Field(primary_key=True, max_length=30)
    status: str = Field(default="active", max_length=10)  # active | paused | done
    result: str | None = Field(default=None, max_length=20)  # winner:A | winner:B | no_difference
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    ended_at: datetime | None = None


class ApplicationVariant(SQLModel, table=True):
    __tablename__ = "application_variant"
    application_id: uuid.UUID = Field(foreign_key="application.id", primary_key=True, ondelete="CASCADE")
    experiment: str = Field(max_length=30)
    variant: str = Field(max_length=1)  # A | B
    overridden: bool = False  # cambiata a mano: fuori dall'esperimento
    assigned_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
