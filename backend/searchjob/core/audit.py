"""Registro di audit: cosa è stato inviato, a chi, quando, con quali allegati."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, Session, SQLModel


class Audit(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    who: str = Field(max_length=255)
    what: str = Field(max_length=255)
    to: str | None = Field(default=None, max_length=255)
    attachments: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    detail: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    at: datetime = Field(default_factory=lambda: datetime.now(UTC))


def record(session: Session, who: str, what: str, to: str | None = None, attachments: list[str] | None = None,
           detail: dict[str, Any] | None = None) -> None:
    session.add(Audit(who=who, what=what, to=to, attachments=attachments or [], detail=detail))
