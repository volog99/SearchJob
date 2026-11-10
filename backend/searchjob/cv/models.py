import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class GeneratedCV(SQLModel, table=True):
    __tablename__ = "generated_cv"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    style: str = Field(max_length=20)
    lang: str = Field(default="it", max_length=5)
    version: int
    job_id: uuid.UUID | None = None
    purpose: str = Field(default="generale", max_length=10)  # generale | annuncio | azienda (CV adattato)
    pdf_document_id: uuid.UUID | None = None
    docx_document_id: uuid.UUID | None = None
    sheet_hash: str | None = Field(default=None, max_length=64)  # impronta della scheda usata (CV «non aggiornato»)
    report: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))  # parole chiave, stile, qualità
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CvTranslation(SQLModel, table=True):
    """Traduzione in inglese di una scheda, per hash della scheda di partenza: si paga una volta sola."""
    __tablename__ = "cv_translation"
    source_hash: str = Field(primary_key=True, max_length=64)
    # dati personali tradotti: spariscono con il profilo
    profile_id: uuid.UUID | None = Field(default=None, foreign_key="profile.id", index=True, ondelete="CASCADE")
    sheet: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
