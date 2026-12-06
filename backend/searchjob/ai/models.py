import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Column, UniqueConstraint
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
    credit_loaded_eur: float | None = None  # «Credito caricato» per il saldo stimato (§6.5)
    credit_loaded_at: datetime | None = None
    # abbonamento: l'amministratore che lo ha attivato, il solo che può usarlo (vuoto = nessuno)
    owner_id: uuid.UUID | None = Field(default=None, foreign_key="user.id", ondelete="CASCADE")
    created_at: datetime = Field(default_factory=_now)


class RoleSetting(SQLModel, table=True):
    __tablename__ = "role_setting"
    role: str = Field(primary_key=True, max_length=60)
    mode: str = Field(default="auto", max_length=10)  # "auto" | "fisso"
    connection_id: uuid.UUID | None = Field(default=None, foreign_key="provider_connection.id", ondelete="SET NULL")
    model: str | None = Field(default=None, max_length=120)
    # riserva (spec Selezione rapida §7.4): "consigliato" | "solo_locali" | "fermati"
    fallback: str = Field(default="consigliato", max_length=12, sa_column_kwargs={"server_default": "consigliato"})
    reserve_model: str | None = Field(default=None, max_length=120)  # modello usato in riserva, se c'è
    reserve_reason: str | None = Field(default=None, max_length=300)
    reserve_since: datetime | None = None
    # scelta iniziale fatta (spec Provider AI liberi §6): vuota = «da scegliere», anche se la riga esiste
    chosen_at: datetime | None = None


class RoleConfig(SQLModel, table=True):
    """Configurazione con nome dei ruoli (spec Selezione rapida §7.3): livello e scelta di ogni ruolo."""

    __tablename__ = "role_config"
    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_role_config_owner_name"),)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(foreign_key="user.id", index=True, ondelete="CASCADE")
    name: str = Field(max_length=80)
    level: str = Field(default="bilanciato", max_length=12)
    choices: dict = Field(default_factory=dict, sa_column=Column(JSON, nullable=False, server_default="{}"))
    active: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    builtin: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})  # «Consigliata»: non si elimina
    updated_at: datetime = Field(default_factory=_now)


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
    cache_read_tokens: int = 0  # parte dell'input letta dalla cache (già in input_tokens)
    cache_write_tokens: int = 0  # parte dell'input scritta in cache (già in input_tokens)
    cost_eur: float = 0.0
    ok: bool = True
    error: str | None = None
    auto: bool = False  # chiamata automatica (non da un clic): conta nel tetto `auto_ai_monthly_cap_eur`
    # registro degli invii al cloud (F55): mai il testo, solo chi, cosa e quanti dati sostituiti
    cloud: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    destination: str = Field(default="", max_length=80, sa_column_kwargs={"server_default": ""})
    subject: str = Field(default="", max_length=20, sa_column_kwargs={"server_default": ""})  # «testo» / «testo e immagine»
    pii_count: int = Field(default=0, sa_column_kwargs={"server_default": "0"})
    created_at: datetime = Field(default_factory=_now, index=True)
