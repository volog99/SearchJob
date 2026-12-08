"""Aziende trovate per le candidature spontanee (spec Candidature spontanee §5)."""

import uuid
from datetime import UTC, date, datetime

from pydantic import BaseModel
from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class CompanyCandidate(BaseModel):
    """Azienda trovata da una fonte, prima della deduplica. Da Places si tiene solo `place_id`."""
    name: str = ""
    domain: str | None = None
    address: str | None = None
    municipality: str | None = None
    lat: float | None = None
    lon: float | None = None
    sector: str | None = None
    found_by: list[str] = []
    place_id: str | None = None


class Company(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    name: str = Field(default="", max_length=300)
    name_norm: str = Field(default="", max_length=300, index=True)
    domain: str | None = Field(default=None, max_length=255, index=True)
    address: str | None = Field(default=None, max_length=300)
    municipality: str | None = Field(default=None, max_length=120)
    lat: float | None = None
    lon: float | None = None
    sector: str | None = Field(default=None, max_length=40)
    found_by: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    place_id: str | None = Field(default=None, max_length=300)  # unico dato di Google Places conservabile
    size: str | None = Field(default=None, max_length=20)
    notes: str | None = Field(default=None, max_length=5000)  # note dell'utente sull'azienda (R10a)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CompanyContact(SQLModel, table=True):
    """Contatto pubblicato dall'azienda (stesso schema di JobContact): dato locale, mai al provider AI."""
    __tablename__ = "company_contact"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    company_id: uuid.UUID = Field(foreign_key="company.id", index=True, ondelete="CASCADE")
    kind: str = Field(max_length=10)  # email | phone | person | form
    value: str = Field(max_length=500)
    origin: str = Field(default="sito_azienda", max_length=15)
    source_url: str | None = Field(default=None, max_length=1000)
    found_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CompanyBlock(SQLModel, table=True):
    """Blocco permanente («non contattare» o blacklist). Si conserva anche dominio e nome normalizzato,
    così un'azienda bloccata non ricompare quando viene ritrovata."""
    __tablename__ = "company_block"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    company_id: uuid.UUID | None = Field(default=None, foreign_key="company.id", ondelete="SET NULL")
    domain: str | None = Field(default=None, max_length=255)
    name_norm: str = Field(default="", max_length=300)
    reason: str = Field(max_length=20)  # do_not_contact | blacklist
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class CompanyPreferred(SQLModel, table=True):
    """Azienda preferita (spec dell'invio §6.6): l'invio aspetta la conferma del capo. Stesso riconoscimento di
    `CompanyBlock` (azienda salvata, dominio o nome normalizzato)."""
    __tablename__ = "company_preferred"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    company_id: uuid.UUID | None = Field(default=None, foreign_key="company.id", ondelete="SET NULL")
    domain: str | None = Field(default=None, max_length=255)
    name: str = Field(default="", max_length=300)
    name_norm: str = Field(default="", max_length=300)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class Outreach(SQLModel, table=True):
    """Candidatura spontanea verso un'azienda. Stati come django-post-office: queued, sent, failed, requeued
    (più manual per i contatti a mano)."""
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    company_id: uuid.UUID = Field(foreign_key="company.id", index=True, ondelete="CASCADE")
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    channel: str = Field(default="email", max_length=10)  # email | form | manual
    recipient: str | None = Field(default=None, max_length=320)  # indirizzo usato per l'invio
    letter: str = ""
    cv_document_id: uuid.UUID | None = None
    variant: str | None = Field(default=None, max_length=1)  # esperimento «fascia»: A mattina, B pomeriggio
    status: str = Field(default="queued", max_length=12)  # draft|queued|sending|sent|requeued|skipped|manual|intervento|closed
    scheduled_time: datetime | None = None
    max_retries: int = 2
    retries: int = 0
    confirmed: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})  # approvata dal capo
    sent_at: datetime | None = None
    claimed_at: datetime | None = None  # preso per l'invio: conta nel tetto anche se poi rimbalza
    followup_at: datetime | None = None
    outcome: str | None = Field(default=None, max_length=30)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AgencyEnrollment(SQLModel, table=True):
    """Iscrizione a un'agenzia per il lavoro (F45): quando, chi è il referente, ogni quanto richiamare."""
    __tablename__ = "agency_enrollment"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    company_id: uuid.UUID = Field(foreign_key="company.id", index=True, ondelete="CASCADE")
    enrolled_on: date | None = None
    enrolled_how: str | None = Field(default=None, max_length=300)  # «in filiale, con il CV di novembre»
    referent_contact_id: uuid.UUID | None = Field(default=None, foreign_key="contact.id", ondelete="SET NULL")
    last_call_on: date | None = None
    recall_every_days: int = Field(default=14, ge=1, le=365)
    missions: str | None = Field(default=None, max_length=1000)
    notes: str | None = Field(default=None, max_length=2000)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
