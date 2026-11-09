import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class Connector(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    name: str = Field(max_length=100)
    transport: str = Field(max_length=10)  # http | stdio
    url: str | None = Field(default=None, max_length=500)
    command: list[str] | None = Field(default=None, sa_column=Column(JSON))
    enabled: bool = True
    tools: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))  # nome, descrizione, schema, read_only
    trusted_tools: list[str] = Field(default_factory=list, sa_column=Column(JSON))  # usabili senza conferma
    status: str = Field(default="da_verificare", max_length=20)  # ok | errore | da_verificare
    last_error: str | None = Field(default=None, max_length=500)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
