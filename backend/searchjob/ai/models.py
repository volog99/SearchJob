import uuid
from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(UTC)


class ProviderConnection(SQLModel, table=True):
    __tablename__ = "provider_connection"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    kind: str = Field(max_length=20)  # "api" | "locale" | "abbonamento"
    provider: str = Field(max_length=40)  # anthropic, openai, gemini, openrouter, deepseek, mistral, ollama, lmstudio
    label: str = Field(max_length=80)
    base_url: str | None = Field(default=None, max_length=300)
    secret_name: str | None = Field(default=None, max_length=120)
    monthly_budget_eur: float | None = None
    created_at: datetime = Field(default_factory=_now)


class RoleSetting(SQLModel, table=True):
    __tablename__ = "role_setting"
    role: str = Field(primary_key=True, max_length=60)
    mode: str = Field(default="auto", max_length=10)  # "auto" | "fisso"
    connection_id: uuid.UUID | None = Field(default=None, foreign_key="provider_connection.id", ondelete="SET NULL")
    model: str | None = Field(default=None, max_length=120)


class AiSettings(SQLModel, table=True):
    __tablename__ = "ai_settings"
    id: int = Field(default=1, primary_key=True)
    level: str = Field(default="bilanciato", max_length=12)


class AiCall(SQLModel, table=True):
    __tablename__ = "ai_call"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    role: str = Field(max_length=60, index=True)
    model: str = Field(max_length=120)
    connection_id: uuid.UUID | None = Field(default=None, index=True)
    profile_id: uuid.UUID | None = Field(default=None, index=True)  # per i token del mese di ogni profilo
    input_tokens: int = 0
    output_tokens: int = 0
    cost_eur: float = 0.0
    ok: bool = True
    error: str | None = None
    created_at: datetime = Field(default_factory=_now, index=True)
