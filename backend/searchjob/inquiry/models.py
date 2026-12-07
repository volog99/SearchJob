"""Tabelle dell'indagine online (spec §4.5). Cache **per soggetto** dentro un profilo, mai tra profili.

- `Inquiry`: la sintesi di un insieme di soggetti per un annuncio; sparisce con profilo e annuncio.
- `InquirySubject`: le prove raccolte per un soggetto (chiave `Subject.key()`), riusate per 30 giorni anche da un
  altro annuncio dello stesso profilo. `inquiry_id` è l'indagine che lo possiede: si mette per la **persona**, così
  le sue prove si cancellano con l'indagine (e con l'annuncio); azienda e agenzia restano nella cache (`None`).
- `InquiryEvidence`: una prova (colonne di `types.Evidence`), cancellata con il suo soggetto."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(UTC)


class Inquiry(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    job_id: uuid.UUID = Field(foreign_key="job.id", index=True, ondelete="CASCADE")
    subject_ids: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    status: str = Field(default="in_attesa_conferma", max_length=20)  # in_attesa_conferma | in_corso | pronta | errore
    estimate: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    report: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    task_id: uuid.UUID | None = Field(default=None, foreign_key="task.id", ondelete="SET NULL")  # avanzamento
    error: str | None = Field(default=None, max_length=300)  # in italiano, per lo stato `errore`
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class InquirySubject(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("profile_id", "subject_key", name="uq_inquirysubject_profile_key"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    inquiry_id: uuid.UUID | None = Field(default=None, foreign_key="inquiry.id", index=True, ondelete="CASCADE")
    subject_key: str = Field(max_length=64)
    kind: str = Field(max_length=20)  # azienda | agenzia | persona
    sources: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))  # SourceStatus
    updated_at: datetime = Field(default_factory=_now, index=True)


class InquiryEvidence(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    subject_id: uuid.UUID = Field(foreign_key="inquirysubject.id", index=True, ondelete="CASCADE")
    n: int = 0
    category: str = Field(max_length=20)
    site: str = Field(max_length=255)
    url: str | None = Field(default=None, max_length=1000)
    title: str = Field(default="", max_length=300)
    excerpt: str = Field(max_length=400)
    published_at: date | None = None
    match: str = Field(default="incerta", max_length=10)
    rating: float | None = None
