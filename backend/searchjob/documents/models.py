import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel

CATEGORIES = ("identita", "lavoro", "formazione", "previdenza", "impiego", "salute", "cv_generati", "annuncio", "altro")
JOB_FILE = "annuncio"  # allegato salvato dal dettaglio di un annuncio: non è un documento dell'utente
SENSITIVE = ("identita",)  # mai ai ruoli automatici; al cloud solo con conferma (spec Provider AI liberi §5)
RESERVED = ("identita", "salute")  # mai nei file esportati, nemmeno il nome (la Salute all'AI va: decisione 4)


class Document(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("profile_id", "sha256"),)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    sha256: str = Field(max_length=64)
    original_name: str = Field(max_length=255)
    archive_name: str | None = Field(default=None, max_length=255)
    storage_path: str = Field(max_length=300)
    mime: str | None = Field(default=None, max_length=100)
    category: str | None = Field(default=None, max_length=20)
    doc_type: str | None = Field(default=None, max_length=60)
    side: str | None = Field(default=None, max_length=10)  # fronte | retro | unico
    group_id: uuid.UUID | None = Field(default=None, index=True)
    upload_batch: uuid.UUID | None = Field(default=None, index=True)  # caricamento di cui fa parte (spec Fase 11 §C)
    job_id: uuid.UUID | None = Field(default=None, foreign_key="job.id", index=True,  # allegato di un annuncio
                                     ondelete="SET NULL")  # (spec JS e formati §6)
    expiry: date | None = None
    encrypted: bool = True
    # immagine intera al cloud «sempre per questo documento» (spec Provider AI liberi §5.2; mai per l'identità)
    cloud_image_ok: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    # «È un documento d'identità?» → «No» per un documento nel dubbio (§5.3): documento normale, ai ruoli sì; la
    # MRZ e la categoria «identita» scelta dall'utente valgono sempre (mai l'immagine senza la sua conferma)
    identity_user_says_no: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    # «contratto»: caricato da «Leggi il contratto» dell'offerta, solo per quella lettura: niente analisi per la
    # scheda (spec Funzioni prima del collaudo §2.4); None = documento caricato nell'archivio
    purpose: str | None = Field(default=None, max_length=20)
    status: str = Field(default="caricato", max_length=20)
    status_message: str | None = None
    ocr_confidence: float | None = None  # media dell'OCR (0–100): None se il testo era già nel file
    read_method: str | None = Field(default=None, max_length=20)  # testo | ocr | testo+ocr | [testo+]ai_locale|ai_testo|ai_immagine
    analyzed_on: str | None = Field(default=None, max_length=5)  # dove l'AI ha analizzato il testo: pc | cloud
    phase: str | None = Field(default="caricato", max_length=30)  # fase dell'analisi mostrata all'utente
    progress: int = Field(default=5, sa_column_kwargs={"server_default": "0"})
    text: str | None = None
    extracted: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
