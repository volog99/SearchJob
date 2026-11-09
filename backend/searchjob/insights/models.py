"""Esperimenti A/B sulle candidature (spec Analisi dei risultati §8)."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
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


class InsightProposal(SQLModel, table=True):
    """Proposta calcolata dai risultati (mai dall'AI), con il dato che la giustifica (spec AR §4)."""
    __tablename__ = "insight_proposal"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    kind: str = Field(max_length=20)  # variante | disattiva_fonte | soglia | fascia
    target: str = Field(default="", max_length=100)  # fonte, esperimento o impostazione interessata
    evidence: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    new_value: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    previous_value: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    status: str = Field(default="new", max_length=10)  # new | applied | ignored | reverted | scartata
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
