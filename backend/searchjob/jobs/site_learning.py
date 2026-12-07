"""Stato di «Impara un sito» (F56): una riga per fonte, salvata a ogni passo, così l'apprendimento in background
riprende da dove si era fermato e il frontend lo segue con il polling.

Qui non entra mai un segreto: gli eventi passano da `core.redact.scrub` e dagli indirizzi si toglie la query. I cookie
stanno solo nella cassaforte (`site_session`)."""

import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, Session, SQLModel, select

from searchjob.core.audit import Audit
from searchjob.core.redact import scrub

MAX_EVENTS = 200
EVENT_CHARS = 240
FINAL = ("finita", "errore", "annullata")
_URL = re.compile(r"(https?://[^\s?#]+)[?#]\S*")


def _now() -> datetime:
    return datetime.now(UTC)


class SiteLearning(SQLModel, table=True):
    __tablename__ = "site_learning"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    source_id: uuid.UUID = Field(foreign_key="source.id", unique=True, index=True, ondelete="CASCADE")
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    # avvio | accesso | lettura | in_pausa | anteprima | finita | errore | annullata
    status: str = Field(default="avvio", max_length=12)
    step: str = Field(default="accesso", max_length=12)  # accesso | lettura | ricetta: da dove si riprende
    login_url: str | None = Field(default=None, max_length=1000)
    question: str | None = Field(default=None, max_length=1200)  # pausa con domanda (anche un indirizzo intero)
    answer: str | None = Field(default=None, max_length=20)
    captchas: int = 0
    confirmed: bool = False  # costo in token già confermato
    only_login: bool = False  # «Rifai accesso»: finito l'accesso non si rilegge il sito
    login_ok: bool = False  # pagina di accesso data dall'utente o da lui confermata (indirizzo completo mostrato)
    events: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    draft: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))  # ricetta proposta e anteprima
    updated_at: datetime = Field(default_factory=_now)


def clean_text(text: str) -> str:
    """Testo di un evento: niente segreti, niente query negli indirizzi."""
    return scrub(_URL.sub(r"\1", text))[:EVENT_CHARS]


def add_event(row: SiteLearning, text: str) -> None:
    n = (row.events[-1]["n"] + 1) if row.events else 1
    row.events = [*row.events, {"n": n, "at": _now().isoformat(), "text": clean_text(text)}][-MAX_EVENTS:]


def update(session: Session, learning_id: uuid.UUID, *, event: str | None = None, **changes: Any) -> SiteLearning:
    """Una scrittura alla volta, sempre su una riga riletta: nessun oggetto lungo che scade dopo il commit."""
    row = session.get(SiteLearning, learning_id)
    if row is None:
        raise LookupError("Apprendimento non trovato")
    for key, value in changes.items():
        setattr(row, key, value)
    if event:
        add_event(row, event)
    row.updated_at = _now()
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def for_source(session: Session, source_id: uuid.UUID) -> SiteLearning | None:
    return session.exec(select(SiteLearning).where(SiteLearning.source_id == source_id)).first()


CAPTCHA_EVENT = "captcha_sito"  # voce del registro (`core.audit`): `to` è la fonte
CAPTCHA_DAYS = 30


def captchas_last_30_days(session: Session, source_id: uuid.UUID) -> int:
    """CAPTCHA incontrati su questa fonte negli ultimi 30 giorni, dal registro. Registro illeggibile o vuoto = 0."""
    since = _now() - timedelta(days=CAPTCHA_DAYS)
    try:
        found = session.exec(select(Audit).where(Audit.what == CAPTCHA_EVENT, Audit.to == str(source_id),
                                                 Audit.at >= since)).all()
    except Exception:  # noqa: BLE001 - un dato accessorio non ferma lo stato dell'apprendimento
        session.rollback()
        return 0
    return len(found)


def needs_attention(row: SiteLearning) -> bool:
    """Notifica e numero su Fonti: c'è una domanda a cui rispondere o un'anteprima da confermare."""
    return row.status not in FINAL and (row.question is not None or row.status == "anteprima")
