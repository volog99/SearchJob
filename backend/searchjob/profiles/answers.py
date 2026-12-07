"""Banca risposte: risposte riutilizzabili alle domande dei form. Mai inventate dall'AI."""

import difflib
import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from sqlmodel import Field, Session, SQLModel, select

from searchjob.profiles.sheet import Sheet

SIMILARITY = 0.85

# Provenienza di una risposta (spec 2026-12-07 §4.5). «somiglianza» = `find_answer`: mai valida in automatico.
AnswerSource = Literal["profilo", "banca", "alias", "lettera", "somiglianza"]
AUTO_SOURCES: frozenset[str] = frozenset({"profilo", "banca", "alias", "lettera"})


@dataclass(frozen=True)
class Resolved:
    text: str
    source: AnswerSource
    ref: str  # da dove viene: campo del profilo, id della risposta o dell'alias; vuoto = nessuna prova


@dataclass(frozen=True)
class Missing:
    """Risposta che SearchJob non ha: l'invio si ferma e la domanda passa al capo."""
    question: str


def usable_in_auto(found: Resolved) -> bool:
    """In «Da solo» vale solo una provenienza esatta e citata (§4.5)."""
    return found.source in AUTO_SOURCES and bool(found.ref)


class Answer(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    question: str
    question_norm: str = Field(index=True)
    answer: str = ""
    origin: str = Field(default="utente", max_length=10)  # scheda | utente
    pending: bool = False
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


def normalize_question(text: str) -> str:
    s = unicodedata.normalize("NFD", text.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w ]", " ", s).split())


def find_answer(session: Session, profile_id: uuid.UUID, question: str) -> Answer | None:
    norm = normalize_question(question)
    answers = session.exec(select(Answer).where(Answer.profile_id == profile_id, Answer.pending == False)).all()  # noqa: E712
    best, score = None, 0.0
    for a in answers:
        ratio = 1.0 if a.question_norm == norm else difflib.SequenceMatcher(None, a.question_norm, norm).ratio()
        if ratio > score:
            best, score = a, ratio
    return best if best and score >= SIMILARITY and best.answer else None


def add_pending_question(session: Session, profile_id: uuid.UUID, question: str) -> Answer:
    norm = normalize_question(question)
    existing = session.exec(select(Answer).where(Answer.profile_id == profile_id, Answer.question_norm == norm)).first()
    if existing:
        return existing
    item = Answer(profile_id=profile_id, question=question, question_norm=norm, pending=True)
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def upsert_answer(session: Session, profile_id: uuid.UUID, question: str, answer: str, origin: str = "utente") -> Answer:
    norm = normalize_question(question)
    item = session.exec(select(Answer).where(Answer.profile_id == profile_id, Answer.question_norm == norm)).first()
    item = item or Answer(profile_id=profile_id, question=question, question_norm=norm)
    if origin == "scheda" and item.origin == "utente" and item.answer:
        return item  # la risposta dell'utente vince sempre
    item.answer, item.origin, item.pending, item.updated_at = answer, origin, False, datetime.now(UTC)
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def seed_from_sheet(session: Session, profile: Any) -> None:
    sheet = Sheet.model_validate(profile.sheet or {})
    seeds: dict[str, str] = {}
    cats = sorted({c for p in sheet.patenti for c in p.categorie})
    if cats:
        seeds["Patenti possedute"] = ", ".join(cats) + (" + CQC" if any(p.cqc for p in sheet.patenti) else "")
    if sheet.disponibilita:
        seeds["Disponibilità"] = sheet.disponibilita
    langs = [f"{lang.language} ({lang.fluency})" if lang.fluency else lang.language for lang in sheet.languages if lang.language]
    if langs:
        seeds["Lingue conosciute"] = ", ".join(langs)
    edu = [e.studyType or e.area for e in sheet.education if e.studyType or e.area]
    if edu:
        seeds["Titolo di studio"] = edu[0] or ""
    for question, answer in seeds.items():
        upsert_answer(session, profile.id, question, answer, origin="scheda")


def resolve(session: Session, profile: Any, question: str, kind: str, *, auto: bool) -> Resolved | Missing:  # noqa: ARG001 - contratto C0
    """Risposta a una domanda del modulo, con la provenienza (§4.5): profilo, banca esatta, alias confermato,
    lettera verificata. Con `auto=True` `find_answer` non si chiama mai. Contratto (C0): la logica arriva in I7;
    fino ad allora ogni domanda è `Missing` e passa al capo."""
    return Missing(question=question)
