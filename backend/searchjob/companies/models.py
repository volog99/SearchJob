"""Aziende trovate per le candidature spontanee (spec Candidature spontanee §5)."""

import uuid
from datetime import UTC, datetime

from pydantic import BaseModel
from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class CompanyCandidate(BaseModel):
    """Azienda trovata da una fonte, prima della deduplica. Da Places si tiene solo `place_id`."""
    name: str = ""
    domain: str | None = None
    address: str | None = None
    municipality: str | None = None
    lat: float | None = None
    lon: float | None = None
    sector: str | None = None
    found_by: list[str] = []
    place_id: str | None = None


class Company(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    name: str = Field(default="", max_length=300)
    name_norm: str = Field(default="", max_length=300, index=True)
    domain: str | None = Field(default=None, max_length=255, index=True)
    address: str | None = Field(default=None, max_length=300)
    municipality: str | None = Field(default=None, max_length=120)
    lat: float | None = None
    lon: float | None = None
    sector: str | None = Field(default=None, max_length=40)
    found_by: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    place_id: str | None = Field(default=None, max_length=300)  # unico dato di Google Places conservabile
    size: str | None = Field(default=None, max_length=20)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
