import uuid
from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class Notification(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    kind: str = Field(max_length=20)  # sopra_soglia | risposta | colloquio | sollecito | serve_intervento | pronta | riepilogo
    title: str = Field(max_length=300)
    body: str | None = None
    link: str | None = Field(default=None, max_length=300)
    read: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
