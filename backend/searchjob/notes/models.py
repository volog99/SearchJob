"""Appunti (spec Appunti §3): Markdown ridotto (grassetto e liste di controllo), versioni giornaliere."""

import uuid
from datetime import UTC, date, datetime

from sqlmodel import Field, SQLModel


class Note(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", unique=True, ondelete="CASCADE")
    content: str = ""
    version: int = 0
    updated_at: datetime | None = None


class NoteVersion(SQLModel, table=True):
    """Una versione «giorno» per giorno (contenuto di fine giornata) più una «prima del ripristino» per ogni
    ripristino: nessuna versione viene mai sovrascritta."""
    __tablename__ = "note_version"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    note_id: uuid.UUID = Field(foreign_key="note.id", index=True, ondelete="CASCADE")
    day: date
    kind: str = Field(default="giorno", max_length=20, sa_column_kwargs={"server_default": "giorno"})  # o prima_del_ripristino
    content: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class NoteLink(SQLModel, table=True):
    """Pezzo del foglio collegato a un annuncio, una candidatura o un contatto. Senza FK (destinazione di tre
    tipi): i collegamenti orfani si saltano in lettura e la pulizia giornaliera li cancella."""
    __tablename__ = "note_link"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    note_id: uuid.UUID = Field(foreign_key="note.id", index=True, ondelete="CASCADE")
    target_kind: str = Field(max_length=12)  # job | application | contact
    target_id: uuid.UUID = Field(index=True)
    snippet: str = Field(max_length=2000)
    anchor: int = 0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
