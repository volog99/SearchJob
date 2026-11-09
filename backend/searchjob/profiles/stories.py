"""Archivio di storie STAR+R del profilo (spec CV e colloqui §6): Situazione, Compito, Azione, Risultato,
Riflessione. Nessun campo obbligatorio; una storia proposta dal Coach resta «da confermare»."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class Story(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    titolo: str = Field(default="", max_length=200)
    situazione: str = ""
    compito: str = ""
    azione: str = ""
    risultato: str = ""
    riflessione: str = ""
    competenze: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    esperienza: int | None = None  # indice dell'esperienza nella scheda
    confermata: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
