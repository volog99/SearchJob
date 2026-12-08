# Modello dell'annuncio normalizzato ispirato a JobSpy/jobspy/model.py (JobPost)
import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict
from sqlalchemy import JSON, Column, Index, and_, text
from sqlmodel import Field, SQLModel, col


class JobPosting(BaseModel):
    model_config = ConfigDict(extra="ignore")
    title: str | None = None
    company: str | None = None
    location: str | None = None
    comune: str | None = None
    contract: str | None = None
    schedule: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_unit: str | None = None
    description: str | None = None
    requirements: list[str] = []
    url: str | None = None
    apply_channel: str | None = None  # email | form | portale
    apply_email: str | None = None
    apply_url: str | None = None
    posted_at: str | None = None
    posted_dates: list[str] = []  # date di pubblicazione diverse dello stesso annuncio (ripubblicazioni)
    expires_at: str | None = None
    read_with: str | None = None  # «Letto con» (spec js-formati §6): pagina, browser, json, documento


DEFAULT_KINDS = ("email_alert", "manual", "adzuna", "jooble")


DEFAULT_KINDS_SQL = "kind IN ('email_alert', 'manual', 'adzuna', 'jooble', 'inpa', 'gu_concorsi', 'agency')"


class Source(SQLModel, table=True):
    """Fonte di annunci di un profilo. `config`: url/tenant, folder IMAP, secret_name per le API."""
    __table_args__ = (Index("uq_source_default_kind", "profile_id", "kind", unique=True,
                            sqlite_where=text(DEFAULT_KINDS_SQL)),)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    kind: str = Field(max_length=30)
    name: str = Field(default="", max_length=200)
    config: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(default="attiva", max_length=20)  # attiva | disattiva | proposta | errore | da_aggiornare
    last_error: str | None = None
    last_run_at: datetime | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


STREAK = "errori_di_fila"  # interno: errori di fila (si azzera con una lettura riuscita o la riaccensione)
OFF_FROM = "spenta_da"  # stato e motivo prima dello spegnimento (interno: non esce dall'API)
EXCEPTION = "exception"  # {accepted_at, text_version}: il sito vieta la lettura automatica e l'utente l'ha accettato
EXCEPTION_KINDS = frozenset({"jobspy"})
EXCEPTION_VERSION = 1
ROBOTS = "robots_txt"  # {host, allowed, crawl_delay}: esito di robots.txt all'ultima lettura, solo informazione


def clear_off_state(source: Source) -> None:
    """Una fonte rimessa «attiva» per altra via non conserva lo stato di prima dello spegnimento."""
    if OFF_FROM in source.config or STREAK in source.config:
        source.config = {k: v for k, v in source.config.items() if k not in (OFF_FROM, STREAK)}


class SourceRecipe(SQLModel, table=True):
    """Ricetta di lettura di una fonte `recipe_page` (spec Fonti intelligenti §4 e §10).
    `fingerprint`: impronta degli elementi letti l'ultima volta, per la riparazione locale senza AI."""
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    source_id: uuid.UUID = Field(foreign_key="source.id", index=True, unique=True, ondelete="CASCADE")
    recipe: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    fingerprint: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))
    version: int = 1
    status: str = Field(default="valida", max_length=20)  # valida | da_aggiornare
    failures: int = 0  # letture consecutive non valide
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SourceReputation(SQLModel, table=True):
    """Voto di un sito di annunci dalle recensioni (spec Fonti intelligenti §5.2), in cache 30 giorni."""
    domain: str = Field(primary_key=True, max_length=255)
    score: int | None = None  # 1–10; None = «n.d.»
    summary: str = Field(default="", max_length=300)
    review_count: int = 0
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class SourceReview(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    domain: str = Field(index=True, max_length=255)
    origin_site: str = Field(max_length=255)
    published_at: str | None = Field(default=None, max_length=20)
    excerpt: str = Field(max_length=600)
    tone: str | None = Field(default=None, max_length=10)  # positivo | neutro | negativo
    url: str = Field(max_length=1000)


class Job(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    source: str = Field(default="manuale", max_length=40)
    url: str | None = Field(default=None, max_length=1000)
    raw_text: str | None = None
    data: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(default="in_analisi", max_length=20)  # in_analisi | pronto | errore
    error: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source_id: uuid.UUID | None = Field(default=None, foreign_key="source.id", ondelete="SET NULL")
    occupation_code: str | None = Field(default=None, max_length=200)  # URI ESCO (spec Dashboard §4.1)
    occupation_label: str | None = Field(default=None, max_length=200, index=True)
    requirements: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))  # regole locali
    no_requirements: bool = False
    canonical_key: str | None = Field(default=None, index=True, max_length=300)
    fingerprint: int | None = None  # SimHash a 64 bit con segno (SQLite)
    posted_at: datetime | None = None
    active: bool = True


class JobContact(SQLModel, table=True):
    """Contatto di un annuncio (spec Fonti intelligenti §7): dato di terzi, solo locale, mai al provider AI."""
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    job_id: uuid.UUID = Field(foreign_key="job.id", index=True, ondelete="CASCADE")
    kind: str = Field(max_length=10)  # email | phone | person | form
    value: str = Field(max_length=500)
    # solo per `kind="person"`: l'email del referente quando il testo la lega a lui (spec dell'invio automatico §4.2)
    person_email: str | None = Field(default=None, max_length=320)
    origin: str = Field(default="annuncio", max_length=15)  # annuncio | sito_azienda
    source_url: str | None = Field(default=None, max_length=1000)
    found_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class JobMatch(SQLModel, table=True):
    __tablename__ = "job_match"
    job_id: uuid.UUID = Field(foreign_key="job.id", primary_key=True, ondelete="CASCADE")
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    score: int = 0
    ai_fit: int = 0
    ats_score: int = 0
    pros: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    gaps: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    scam_flags: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    excluded_reasons: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    labels: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))  # etichette con malus
    requirements: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))  # con «stato»
    origins: dict[str, list[str]] = Field(default_factory=dict, sa_column=Column(JSON))  # annuncio | stima
    status: str = Field(default="nuovo", max_length=12)  # nuovo | salvato | scartato
    discard_reason: str | None = None
    deep: bool = False  # analisi approfondita già fatta: non si ripete
    discard_note: str | None = Field(default=None, max_length=500)
    discarded_at: datetime | None = None
    saved_at: datetime | None = None  # quando è diventato «salvato» (Registro delle attività, otto funzioni T5)
    discard_snapshot: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))  # cosa ha appreso


class SearchRun(SQLModel, table=True):
    """Riepilogo di una ricerca: raccolti → nuovi → esclusi → valutati → sopra soglia."""
    __tablename__ = "search_run"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None
    collected: int = 0
    new: int = 0
    merged: int = 0
    excluded: int = 0
    scored: int = 0
    above_threshold: int = 0
    errors: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    # righe informative, non errori: es. fonti rinviate al giro dopo dal tetto del modello locale
    notes: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False, server_default="[]"))
    # F16: un evento per fonte, in ordine (nome, esito, annunci, motivo); l'avanzamento in diretta lo legge dal database
    events: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON, nullable=False, server_default="[]"))
    saved_search_id: uuid.UUID | None = None  # la ricerca salvata ripetuta, se c'è
    status: str = Field(default="in_corso", max_length=12)  # in_corso | completata | errore


def is_listing() -> Any:
    """Condizione sui `Job` che sono annunci veri: non le candidature spontanee né quelle fatte fuori da SearchJob
    (`source = "fuori"`). L'unico posto in cui si dice, per ogni elenco o calcolo sugli annunci."""
    return and_(col(Job.source) != "spontanea", col(Job.source) != "fuori")
