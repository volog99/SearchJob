"""Tabelle delle ricette dei moduli (spec invio automatico §4.3). Modulo leggero, registrato da `searchjob.models`:
la logica sta in `recipe.py` e `learning.py`. Entrambe sono dell'utente (`owner_id`) e vanno via con lui; la riga
dell'apprendimento va via anche col profilo che l'ha avviata."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel


def now() -> datetime:
    return datetime.now(UTC)


class FormRecipe(SQLModel, table=True):
    __tablename__ = "form_recipe"
    __table_args__ = (UniqueConstraint("owner_id", "ats", "tenant", "version", name="uq_form_recipe_version"),)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    ats: str = Field(max_length=40)
    tenant: str = Field(default="", max_length=255)  # "" = ricetta di base dell'ATS
    version: int = 1
    previous_id: uuid.UUID | None = None
    steps: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))  # RecipeStep: recipe.steps_of
    ok_runs: int = 0
    status: str = Field(default="nuova", max_length=16)  # nuova | fidata | da_reimparare
    updated_at: datetime = Field(default_factory=now)
    last_ok_at: datetime | None = None


class FormLearning(SQLModel, table=True):
    __tablename__ = "form_learning"
    __table_args__ = (UniqueConstraint("owner_id", "ats", "tenant", name="uq_form_learning_key"),)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")  # chi l'ha avviato
    ats: str = Field(max_length=40)
    tenant: str = Field(default="", max_length=255)
    status: str = Field(default="avvio", max_length=12)  # avvio | in_corso | in_pausa | finita | errore
    step: int = 0  # passo del modulo da cui si riprende
    question: str | None = Field(default=None, max_length=1200)  # pausa con una domanda per l'utente
    recipe_id: uuid.UUID | None = None  # versione della ricetta che si sta imparando o riparando
    events: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    draft: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))  # passi proposti, senza valori
    updated_at: datetime = Field(default_factory=now)
