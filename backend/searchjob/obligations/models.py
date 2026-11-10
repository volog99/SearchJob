"""Obblighi segnati «fatto», convocazioni e promemoria già inviati (spec Obblighi §4). Dati sensibili: solo in locale."""

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(UTC)


class ObligationDone(SQLModel, table=True):
    __tablename__ = "obligation_done"
    __table_args__ = (UniqueConstraint("profile_id", "kind", "key", "due_on", name="uq_obligation_done"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    kind: str = Field(max_length=8)  # naspi | adi
    key: str = Field(max_length=40)
    due_on: date
    done_on: date
    note: str | None = Field(default=None, max_length=500)


class Summons(SQLModel, table=True):
    """Convocazione (CPI, servizi sociali): diventa promemoria e voce del registro."""

    __tablename__ = "summons"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    at: datetime
    place: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=500)
    done: bool = False
    created_at: datetime = Field(default_factory=_now)


class ObligationNotice(SQLModel, table=True):
    """Promemoria già mostrato: niente doppioni (7 giorni prima, 1 giorno prima, il giorno stesso)."""

    __tablename__ = "obligation_notice"
    __table_args__ = (UniqueConstraint("profile_id", "ref", "offset_days", name="uq_obligation_notice"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    ref: str = Field(max_length=80)  # «naspi:contatto_cpi:2026-11-16» o «summons:<id>»
    offset_days: int
    sent_at: datetime = Field(default_factory=_now)
