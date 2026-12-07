"""Rubrica (spec Contatti §4): dati di terzi, solo locali, mai al provider AI."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(UTC)


class Contact(SQLModel, table=True):
    """Almeno uno tra email e telefono, tranne le connessioni di LinkedIn (`origin="linkedin"`: URL del profilo, o nome
    e azienda); tutto il resto è facoltativo. `expires_at` None = permanente."""
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    name: str | None = Field(default=None, max_length=200)
    role: str | None = Field(default=None, max_length=200)
    company_name: str | None = Field(default=None, max_length=300)
    company_id: uuid.UUID | None = Field(default=None, foreign_key="company.id", ondelete="SET NULL")
    email: str | None = Field(default=None, max_length=320, index=True)
    phone: str | None = Field(default=None, max_length=20, index=True)  # E.164
    linkedin_url: str | None = Field(default=None, max_length=500)  # inserito dall'utente o dal suo export
    notes: str | None = Field(default=None, max_length=5000)
    status: str = Field(default="normal", max_length=20)  # normal | do_not_contact
    email_bounced: bool = False
    # CRM (spec connettori e carriera §2.6): facoltativi, vuoti = non usati
    tie_strength: int | None = Field(default=None, ge=1, le=3)  # forza del legame: 1 debole, 3 forte
    recontact_weeks: int | None = Field(default=None, ge=1, le=104)  # «risentirsi ogni N settimane»
    # recapiti dei contatti uniti a questo (email minuscole, telefoni E.164): restano riconosciuti e bloccabili
    alt_values: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False, server_default="[]"))
    # contatti che l'utente ha detto non essere la stessa persona (proposta di unione scartata)
    not_same_as: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False, server_default="[]"))
    expires_at: datetime | None = None
    # «linkedin»: dalla rete dell'utente (Connections.csv), nascosto dalla vista normale (scelta 2b); altrimenti «manuale»
    origin: str = Field(default="manuale", max_length=20, sa_column_kwargs={"server_default": "manuale"})
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class ContactLink(SQLModel, table=True):
    __tablename__ = "contact_link"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    contact_id: uuid.UUID = Field(foreign_key="contact.id", index=True, ondelete="CASCADE")
    job_id: uuid.UUID | None = Field(default=None, foreign_key="job.id", index=True, ondelete="CASCADE")
    application_id: uuid.UUID | None = Field(default=None, foreign_key="application.id", ondelete="CASCADE")
    company_id: uuid.UUID | None = Field(default=None, foreign_key="company.id", ondelete="CASCADE")
    origin: str = Field(max_length=20)  # annuncio | sito_aziendale | risposta_email | manuale | linkedin
    source_url: str | None = Field(default=None, max_length=1000)
    found_at: datetime = Field(default_factory=_now)


class ContactEvent(SQLModel, table=True):
    __tablename__ = "contact_event"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    contact_id: uuid.UUID = Field(foreign_key="contact.id", index=True, ondelete="CASCADE")
    kind: str = Field(max_length=20)  # email_inviata | email_ricevuta | chiamata | colloquio | nota
    at: datetime = Field(default_factory=_now)
    summary: str | None = Field(default=None, max_length=1000)
    application_id: uuid.UUID | None = Field(default=None, foreign_key="application.id", ondelete="SET NULL")
    message_ref: str | None = Field(default=None, max_length=300)


class ContactReminder(SQLModel, table=True):
    __tablename__ = "contact_reminder"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    contact_id: uuid.UUID = Field(foreign_key="contact.id", index=True, ondelete="CASCADE")
    due_at: datetime
    text: str = Field(default="", max_length=500)
    done: bool = False
