import uuid

from sqlmodel import Field, SQLModel


class MailSeen(SQLModel, table=True):
    """Email già esaminate (solo un'impronta, mai il contenuto): ogni ora non si rielaborano."""
    __tablename__ = "mail_seen"
    profile_id: uuid.UUID = Field(foreign_key="profile.id", primary_key=True, ondelete="CASCADE")
    digest: str = Field(primary_key=True, max_length=64)
