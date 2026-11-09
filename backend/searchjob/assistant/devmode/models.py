import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class DevChange(SQLModel, table=True):
    __tablename__ = "dev_change"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    requested_by: uuid.UUID = Field(foreign_key="user.id", ondelete="CASCADE")
    task: str = Field(max_length=4000)
    # in_corso | pronta | test_rossi | errore | applicata | scartata | annullata
    status: str = Field(default="in_corso", max_length=20)
    reason: str | None = Field(default=None, max_length=1000)
    base: str | None = Field(default=None, max_length=64)
    files: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    diffstat: str | None = None
    diff: str | None = None
    suite_ok: bool = False
    suite_summary: str | None = None
    restore_tag: str | None = Field(default=None, max_length=100)
    head_sha: str | None = Field(default=None, max_length=64)  # commit rivisto: si applica esattamente questo
    merge_sha: str | None = Field(default=None, max_length=64)  # merge di «Applica»: serve ad annullare solo lui
    log: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = None
