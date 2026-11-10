"""Dettagli di un'offerta (spec Confronto offerte §3): una riga per candidatura in stato «offerta»."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Column, Text
from sqlmodel import Field, SQLModel


class OfferDetails(SQLModel, table=True):
    __tablename__ = "offer_details"

    application_id: uuid.UUID = Field(foreign_key="application.id", primary_key=True, ondelete="CASCADE")
    ral: float | None = None
    mensilita: int | None = None
    contratto: str | None = Field(default=None, max_length=80)
    durata_mesi: int | None = None
    prova_giorni: int | None = None
    orario: str | None = Field(default=None, max_length=120)
    benefit: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))  # {nome, valore_mese}
    scadenza_risposta: date | None = None
    origine: dict[str, str] = Field(default_factory=dict, sa_column=Column(JSON))  # campo → annuncio | manuale
    bozza: str | None = Field(default=None, sa_column=Column(Text))  # risposta all'azienda: mai all'AI
    bozza_at: datetime | None = None
