import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel


class Finding(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("profile_id", "fingerprint"),)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    kind: str = Field(max_length=20)  # incongruenza | buco | mancante_nel_cv | scadenza | forma
    message: str
    action: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    status: str = Field(default="aperta", max_length=10)  # aperta | risolta | ignorata
    fingerprint: str = Field(max_length=200)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
