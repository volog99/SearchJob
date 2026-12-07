"""Dettagli di un'offerta (spec Confronto offerte §3): una riga per candidatura in stato «offerta»."""

import uuid
from datetime import UTC, date, datetime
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


class ContractReading(SQLModel, table=True):
    """Ultima lettura del contratto o della lettera d'offerta di una candidatura (spec Funzioni prima del collaudo
    §2.4). Le citazioni sono testo del documento: la riga va via con il documento, la candidatura e il profilo."""

    __tablename__ = "contract_reading"

    application_id: uuid.UUID = Field(foreign_key="application.id", primary_key=True, ondelete="CASCADE")
    document_id: uuid.UUID = Field(foreign_key="document.id", index=True, ondelete="CASCADE")
    items: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))  # ClauseCheck
    analyzed_on: str | None = Field(default=None, max_length=5)  # pc | cloud
    truncated: bool = False  # letta solo la prima parte del documento
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
