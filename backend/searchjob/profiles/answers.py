"""Banca risposte: risposte riutilizzabili alle domande dei form. Mai inventate dall'AI."""

import difflib
import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import UniqueConstraint
from sqlalchemy.exc import IntegrityError
from sqlmodel import Field, Session, SQLModel, select

from searchjob.profiles.contacts import effective_contacts
from searchjob.profiles.sheet import Sheet, split_name

SIMILARITY = 0.85
SUGGEST_COSINE = 0.8  # affinità locale per proporre un alias: solo una proposta, decide il capo
# Domande che passano sempre al capo (RAL attuale: D.Lgs. 96/2026): le usa anche `forms.fields.classify`
RESERVED: dict[str, str] = {
    "identita": r"carta d.?identit|passaport|passport|documento d.?identit|identity (card|document)|"
                r"patente.*(fronte|retro|scansione|copia)",
    "sensibile": r"categori\w* protett|68/99|invalidit|disabilit|disabled|stato civile|marital|\bfigli\b|children|"
                 r"\bsesso\b|gender|\bsex\b|etni|ethnic|\brace\b|religion|salute|health|gravidanz|pregnan|"
                 r"orientamento|sexual|veteran|militare|pronoun|\bnascita\b|\bbirth|\bdob\b|"
                 r"codice fiscale|tax code|\bcap\b|zip|postal code|indirizzo(?! ?(e-?mail|di posta))|street address|"
                 r"nazionalit|citizenship",
    "codice": r"codice di verifica|verification code|\botp\b|one.time password|captcha",  # monouso e CAPTCHA
    "ral_attuale": r"(\bral\b|retribuzion|stipendi|salar|salary|compensation)[^?]{0,25}(attual|corrent|precedent|"
                   r"ultim|current|percepit|odiern|history|present)|(attual|corrent|precedent|ultim|current|"
                   r"previous|last|past|present|odiern)\w*[^?]{0,25}(\bral\b|retribuzion|stipendi|salary)",
}
_NEVER = frozenset(RESERVED)
_RESERVED_TEXT = re.compile("|".join(f"(?:{rx})" for rx in RESERVED.values()), re.I)
_NAMES = frozenset({"nome", "cognome", "nome_completo"})
_EXACT_ONLY = re.compile(r"^\W*(s[iì]|no|non|nessun\w*|cert(o|amente)|yes)\b|\d", re.I)  # sì/no, numeri e date: mai per somiglianza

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


class AnswerAlias(SQLModel, table=True):
    """Formulazione diversa che il capo ha confermato una volta per una risposta della banca (§4.5 punto 3)."""
    __tablename__ = "answer_alias"
    __table_args__ = (UniqueConstraint("profile_id", "question_norm", name="uq_answer_alias_question"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    answer_id: uuid.UUID = Field(foreign_key="answer.id", index=True, ondelete="CASCADE")
    question: str
    question_norm: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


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


def _usable(item: Answer | None, profile_id: uuid.UUID) -> bool:
    return item is not None and item.profile_id == profile_id and not item.pending and bool(item.answer)


def _alias(session: Session, profile_id: uuid.UUID, norm: str) -> AnswerAlias | None:
    return session.exec(select(AnswerAlias).where(AnswerAlias.profile_id == profile_id,
                                                  AnswerAlias.question_norm == norm)).first()


def confirm_alias(session: Session, profile_id: uuid.UUID, question: str, answer_id: uuid.UUID) -> AnswerAlias | None:
    """Solo su conferma del capo. None se la domanda è vuota o la risposta non è sua, o è ancora da scrivere."""
    norm = normalize_question(question)
    if not norm or not _usable(session.get(Answer, answer_id), profile_id):
        return None
    item = _alias(session, profile_id, norm) or AnswerAlias(profile_id=profile_id, answer_id=answer_id,
                                                            question=question, question_norm=norm)
    item.answer_id = answer_id
    session.add(item)
    try:
        session.commit()
    except IntegrityError:  # doppio clic: la riga è già nata
        session.rollback()
        return _alias(session, profile_id, norm)
    session.refresh(item)
    return item


def suggest_alias(session: Session, profile_id: uuid.UUID, question: str) -> Answer | None:
    """La risposta della banca con la formulazione più vicina, da proporre al capo: non vale finché non conferma.
    Affinità locale se il modello c'è, altrimenti somiglianza del testo; nulla esce dal PC."""
    from searchjob.affinity import model

    norm = normalize_question(question)
    bank = [a for a in session.exec(select(Answer).where(Answer.profile_id == profile_id)).all()
            if _usable(a, profile_id) and a.question_norm != norm]
    if not norm or not bank:
        return None
    if model.available():
        vectors = model.encode([norm, *(a.question_norm for a in bank)])
        scores, floor = [float(x) for x in vectors[1:] @ vectors[0]], SUGGEST_COSINE
    else:
        scores = [difflib.SequenceMatcher(None, a.question_norm, norm).ratio() for a in bank]
        floor = SIMILARITY
    score, best = max(zip(scores, bank, strict=True), key=lambda pair: pair[0])
    return best if score >= floor else None


def profile_values(profile: Any) -> dict[str, str | None]:
    """I campi del modulo che si leggono da scheda e contatti, per nome del campo (`forms.fields.KINDS`)."""
    sheet = Sheet.model_validate(profile.sheet or {})
    first, last = split_name(sheet.basics.name or profile.name)
    contacts = effective_contacts(profile)
    url = sheet.basics.url or ""
    full = " ".join(x for x in (first, last) if x) or None
    return {"nome": first, "cognome": last, "nome_completo": full, "email": contacts.email, "telefono": contacts.phone,
            "citta": sheet.basics.location.city, "linkedin": url if "linkedin" in url.lower() else None}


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


def resolve(session: Session, profile: Any, question: str, kind: str, *, auto: bool) -> Resolved | Missing:
    """Risposta a una domanda del modulo, con la provenienza (§4.5): profilo, banca esatta, alias confermato; solo
    senza `auto`, la somiglianza di `find_answer`. `kind` è il nome del campo (`forms.fields.classify`).
    La risposta aperta dalla lettera è `applications.letter.open_answer` (qui la lettera non c'è)."""
    missing = Missing(question=question)
    if kind in _NEVER or _RESERVED_TEXT.search(question):
        return missing
    # in automatico il nome del profilo («Magazziniere») non vale come nome della persona
    unnamed = auto and kind in _NAMES and not Sheet.model_validate(profile.sheet or {}).basics.name
    if not unnamed and (value := profile_values(profile).get(kind)):
        return Resolved(value, "profilo", f"profilo:{kind}")
    norm = normalize_question(question)
    if not norm:
        return missing
    exact = session.exec(select(Answer).where(Answer.profile_id == profile.id, Answer.question_norm == norm)).first()
    if exact and _usable(exact, profile.id):
        return Resolved(exact.answer, "banca", f"answer:{exact.id}")
    alias = _alias(session, profile.id, norm)
    if alias and (item := session.get(Answer, alias.answer_id)) and _usable(item, profile.id):
        return Resolved(item.answer, "alias", f"alias:{alias.id}")
    if auto:
        return missing
    similar = find_answer(session, profile.id, question)
    if similar is None or _EXACT_ONLY.search(similar.answer):
        return missing
    return Resolved(similar.answer, "somiglianza", f"answer:{similar.id}")
