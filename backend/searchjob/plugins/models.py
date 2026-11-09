import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class Plugin(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str = Field(max_length=60, unique=True)
    version: str = Field(max_length=30)
    description: str = Field(default="", max_length=500)
    author: str | None = Field(default=None, max_length=100)
    enabled: bool = True
    installed_by: uuid.UUID = Field(foreign_key="user.id", ondelete="CASCADE")
    commands: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    connectors: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    installed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
