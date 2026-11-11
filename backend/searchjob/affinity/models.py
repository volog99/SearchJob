"""Vettori dell'affinità: uno per annuncio e uno per profilo, con l'impronta del testo da cui nascono."""

import uuid

from sqlmodel import Field, SQLModel


class JobVector(SQLModel, table=True):
    __tablename__ = "job_vector"
    job_id: uuid.UUID = Field(foreign_key="job.id", primary_key=True, ondelete="CASCADE")
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    digest: str = Field(max_length=64)
    vec: bytes


class ProfileVector(SQLModel, table=True):
    __tablename__ = "profile_vector"
    profile_id: uuid.UUID = Field(foreign_key="profile.id", primary_key=True, ondelete="CASCADE")
    digest: str = Field(max_length=64)
    vec: bytes
