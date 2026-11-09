"""Errori degli agenti AI e regole apprese (spec Errori agenti §6). Globali, come i ruoli."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel

SEVERITIES = ("banale", "medio", "grave", "critico")


def _now() -> datetime:
    return datetime.now(UTC)


class AgentError(SQLModel, table=True):
    __tablename__ = "agent_error"
    __table_args__ = (UniqueConstraint("role", "kind", name="uq_agent_error_role_kind"),)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    role: str = Field(max_length=60)
    kind: str = Field(max_length=60)
    severity: str = Field(default="medio", max_length=10)  # banale | medio | grave | critico
    status: str = Field(default="aperto", max_length=10)  # aperto | risolto
    count: int = 1
    first_at: datetime = Field(default_factory=_now)
    last_at: datetime = Field(default_factory=_now)
    samples: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))  # ultime 3
    repeated_after_rule: bool = False
    proposal: str | None = None
    proposal_reason: str | None = None


class RoleRule(SQLModel, table=True):
    __tablename__ = "role_rule"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    role: str = Field(max_length=60, index=True)
    text: str = Field(max_length=300)
    active: bool = True
    agent_error_id: uuid.UUID | None = Field(default=None, foreign_key="agent_error.id", ondelete="SET NULL")
    created_at: datetime = Field(default_factory=_now)
    created_by: uuid.UUID | None = None
