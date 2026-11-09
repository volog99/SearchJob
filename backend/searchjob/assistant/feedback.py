"""Segnalazioni di errori e richieste di funzioni raccolte dall'assistente (spec §9)."""

import uuid
from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class Feedback(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    profile_id: uuid.UUID | None = Field(default=None, foreign_key="profile.id", ondelete="SET NULL")
    text: str = Field(max_length=4000)
    source: str = Field(default="assistente", max_length=20)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
