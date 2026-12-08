import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(UTC)


class MailAccount(SQLModel, table=True):
    __tablename__ = "mail_account"
    address: str = Field(primary_key=True, max_length=255)
    owner_id: uuid.UUID | None = Field(default=None, foreign_key="user.id", index=True, ondelete="CASCADE")
    smtp_host: str = Field(max_length=255)
    smtp_port: int = 587
    security: str = Field(default="starttls", max_length=10)  # starttls | ssl | none
    username: str | None = Field(default=None, max_length=255)
    imap_host: str | None = Field(default=None, max_length=255)  # vuoto: smtp.x → imap.x
    imap_port: int = 993
    alerts_folder: str = Field(default="Annunci", max_length=255)
    replies_folder: str = Field(default="INBOX", max_length=255)  # dove arrivano le risposte delle aziende


class Application(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("profile_id", "job_id"),)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    job_id: uuid.UUID = Field(foreign_key="job.id", ondelete="CASCADE")
    kind: str = Field(default="job", max_length=12)  # job | spontaneous (candidatura spontanea)
    outreach_id: uuid.UUID | None = Field(default=None, foreign_key="outreach.id", ondelete="SET NULL")
    channel: str = Field(default="email", max_length=20)
    status: str = Field(default="preparazione", max_length=20)
    reason: str | None = None
    sent_at: datetime | None = None
    # esito dell'invio (spec dell'invio §4.6): confermata | in_attesa | incerto; vuoto = non tracciato
    outcome: str | None = Field(default=None, max_length=12)
    # «Andamento» (spec funzioni §2.9, contratto C0 di `applications/stops.py`): chi ha inviato (`SentBy`: capo |
    # da_solo; vuoto = «non noto», candidature di prima), il codice dell'ultima fermata (`STOP_CODES`) e i secondi
    # del capo sulla candidatura nell'app
    sent_by: str | None = Field(default=None, max_length=10)
    stop_code: str | None = Field(default=None, max_length=30)
    capo_seconds: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    attachments: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    status_manual: bool = False  # stato corretto a mano: le risposte lette non lo cambiano più
    interview_at: datetime | None = None
    interview_location: str | None = Field(default=None, max_length=300)
    interview_minutes: int | None = Field(default=None, ge=5, le=600)  # durata del colloquio; vuota = non nota
    interview_kind: str | None = Field(default=None, max_length=12)  # rh | tecnico | inglese | gruppo (F31)
    interview_kind_why: str | None = Field(default=None, max_length=300)  # «Scelto da me: …»
    interview_outcome: str | None = Field(default=None, max_length=12)  # bene | cosi_cosi | male
    interview_notes: str | None = Field(default=None, max_length=4000)
    note: str | None = Field(default=None, max_length=2000)  # «Nota» di una candidatura fatta fuori (R8b)
    followup_draft: str | None = None
    cv_snapshot: str | None = Field(default=None, max_length=300)  # CV come inviato (file cifrato), R10a
    job_snapshot: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))  # copia congelata dell'annuncio
    followup_sent_at: datetime | None = None
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class ApplicationEvent(SQLModel, table=True):
    __tablename__ = "application_event"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(foreign_key="application.id", index=True, ondelete="CASCADE")
    kind: str = Field(max_length=40)
    detail: str | None = None
    screenshot: str | None = Field(default=None, max_length=300)  # percorso del file cifrato
    created_at: datetime = Field(default_factory=_now)


class InterviewPrep(SQLModel, table=True):
    """Scheda di preparazione al colloquio (solo da annuncio e scheda personale)."""
    __tablename__ = "interview_prep"
    application_id: uuid.UUID = Field(foreign_key="application.id", primary_key=True, ondelete="CASCADE")
    data: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now)


class InterviewDebrief(SQLModel, table=True):
    """Scheda di riflessione dopo un colloquio (spec CV e colloqui §6)."""
    __tablename__ = "interview_debrief"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    application_id: uuid.UUID = Field(foreign_key="application.id", index=True, ondelete="CASCADE")
    domande: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    bene: str = ""
    migliorare: str = ""
    storie_usate: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
