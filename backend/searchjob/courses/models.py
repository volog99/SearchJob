"""Risultati delle ricerche di corsi (salvati 30 giorni) e corsi seguiti (spec Corsi gratuiti §4)."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(UTC)


class CourseResult(SQLModel, table=True):
    __tablename__ = "course_result"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    gap: str = Field(max_length=120, index=True)  # lacuna normalizzata (minuscolo)
    title: str = Field(max_length=300)
    provider: str | None = Field(default=None, max_length=200)  # ente (dominio del sito)
    url: str = Field(max_length=1000)
    free: bool = False  # gratuito o finanziato
    deadline: date | None = None  # scadenza delle iscrizioni, se scritta
    fallback: bool = False  # dall'elenco generale (corsi.yaml)
    summary: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))  # riassunto AI, chiesto al clic
    found_at: datetime = Field(default_factory=_now)


class CourseTaken(SQLModel, table=True):
    __tablename__ = "course_taken"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    title: str = Field(max_length=300)
    url: str | None = Field(default=None, max_length=1000)
    started_on: date | None = None
    ended_on: date | None = None
    certificate: str | None = Field(default=None, max_length=200)
    created_at: datetime = Field(default_factory=_now)
