import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import HTTPException
from sqlalchemy import JSON, Column
from sqlmodel import Field, Session, SQLModel

ApplyMode = Literal["manuale", "approvazione", "automatica"]


class Profile(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    name: str = Field(max_length=120)
    sheet: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    preferences: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    contacts: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    apply_mode: str = Field(default="manuale", max_length=20)
    learned: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))  # riepilogo degli scarti
    cv_settings: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))  # studio «Crea CV» (Fase 11)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ProfileCreate(SQLModel):
    name: str = Field(min_length=1, max_length=120)


class ProfileUpdate(SQLModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    apply_mode: ApplyMode | None = None


def get_owned_profile(session: Session, user: Any, profile_id: uuid.UUID) -> Profile:
    profile = session.get(Profile, profile_id)
    if profile is None or (profile.owner_id != user.id and not user.is_superuser):
        raise HTTPException(status_code=404, detail="Profilo non trovato")
    return profile
