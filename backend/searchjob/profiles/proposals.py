# Ripristino delle date ispirato a Resume-Matcher/apps/backend/app/services/parser.py (restore_dates_from_markdown)
"""Analisi dei documenti con l'AI e proposte di modifica alla scheda, da accettare o rifiutare."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from pydantic import ValidationError
from sqlalchemy import JSON, Column, update
from sqlmodel import Field, Session, SQLModel

from searchjob.ai.runner import AllModelsFailed, run_role
from searchjob.core import tasks
from searchjob.documents.classify import classify, find_expiry
from searchjob.documents.identity import detect_identity, has_mrz, parse_mrz_text
from searchjob.documents.models import Document
from searchjob.documents.naming import archive_name
from searchjob.documents.pairing import auto_pair
from searchjob.notifications.service import notify
from searchjob.profiles import auto_accept
from searchjob.profiles.dates import parse_it_date
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import (
    Patch,
    Sheet,
    Source,
    apply_patch,
    conflicts,
    split_name,
)

MAX_TEXT = 30000


class Proposal(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    document_id: uuid.UUID | None = Field(default=None, foreign_key="document.id", ondelete="CASCADE")
    patch: dict[str, Any] = Field(sa_column=Column(JSON))
    conflict: list[dict[str, Any]] | None = Field(default=None, sa_column=Column(JSON))
    status: str = Field(default="in_attesa", max_length=12)  # in_attesa|accettata|rifiutata|automatica|annullata|doppione
    previous: dict[str, Any] | None = Field(default=None, sa_column=Column(JSON))  # per «Annulla» di un aggiornamento
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


def _normalize_dates(value: dict[str, Any]) -> dict[str, Any]:
    out = dict(value)
    for key in ("startDate", "endDate", "data", "scadenza", "date"):
        if isinstance(out.get(key), str):
            parsed = parse_it_date(out[key])
            if parsed is not None:
                iso = parsed.to_iso()
                if iso is None:
                    out.pop(key)
                else:
                    out[key] = iso
    return out


def _parse_expiry(value: str | None) -> date | None:
    parsed = parse_it_date(value) if value else None
    if parsed is None or parsed.year is None:
        return None
    return date(parsed.year, parsed.month or 12, 1 if parsed.month else 31)


def analyze_document(session: Session, doc: Document) -> int:
    """Analizza il documento e crea le proposte; restituisce quanti dati sono entrati da soli."""
    profile = session.get(Profile, doc.profile_id)
    assert profile is not None
    identity = detect_identity(doc.text)
    if identity:
        _archive_identity(session, doc, profile, identity)
        return 0
    found, expiry = classify(doc.text), find_expiry(doc.text)
    if found and found.sensitive:  # dati sanitari (GDPR art. 9): restano sul PC, niente AI cloud
        doc.category, doc.doc_type, doc.expiry, doc.status = found.category, found.doc_type, expiry, "analizzato"
        _set_archive_name(doc, profile)
        return 0
    payload = {"tipo_file": doc.original_name.rsplit(".", 1)[-1].lower(), "testo": (doc.text or "")[:MAX_TEXT]}
    if found:
        payload["tipo_riconosciuto"] = found.doc_type
    try:
        result = run_role("analista_documenti", payload, profile_id=profile.id, session=session)
    except AllModelsFailed as exc:
        doc.status, doc.status_message = "da_verificare", f"Analisi AI non disponibile: {exc}"
        if found:  # il tipo riconosciuto sul PC basta per archiviarlo bene
            doc.category, doc.doc_type, doc.expiry = found.category, found.doc_type, expiry
            _set_archive_name(doc, profile)
        return 0
    doc.category = found.category if found else result.get("category")
    doc.doc_type = found.doc_type if found else result.get("doc_type")
    doc.expiry, doc.extracted = expiry or _parse_expiry(result.get("expiry")), result
    sheet = Sheet.model_validate(profile.sheet or {})
    created: list[Proposal] = []
    for raw in result.get("patches", []):
        try:
            patch = Patch(op=raw["op"], path=raw["path"], value=_normalize_dates(raw["value"]),
                          source=Source(document_id=doc.id))
        except (ValidationError, KeyError, TypeError):  # patch non valida (es. `update` su un elenco): si scarta
            continue
        found = [c.model_dump(mode="json") for c in conflicts(sheet, patch)]
        created.append(Proposal(profile_id=profile.id, document_id=doc.id,
                                patch=patch.model_dump(mode="json"), conflict=found or None))
    session.add_all(created)
    added, pending = auto_accept.apply_safe(session, profile, created)
    if created:
        notify(session, profile.id, "documento",  # il nome nel titolo: una notifica per documento (regola 153)
               f"Documento analizzato: «{doc.original_name}», {added} dati aggiunti, {pending} da confermare",
               link="/profilo")
    doc.status, doc.status_message = "analizzato", None
    _set_archive_name(doc, profile)
    return added


def _archive_identity(session: Session, doc: Document, profile: Profile, identity: str) -> None:
    doc.category, doc.doc_type, doc.status = "identita", identity, "analizzato"
    mrz = parse_mrz_text(doc.text or "")
    if mrz and mrz.get("expiration_date"):
        doc.expiry = date.fromisoformat(mrz["expiration_date"])
    doc.expiry = doc.expiry or find_expiry(doc.text)
    doc.extracted = {"mrz": has_mrz(doc.text), "len": len(doc.text or "")}  # per riconoscere il retro
    doc.text = None  # il testo di un documento d'identità non resta in chiaro nel database
    other = auto_pair(session, doc)
    for side in (doc, other) if other else (doc,):
        _set_archive_name(side, profile)


def _set_archive_name(doc: Document, profile: Profile) -> None:
    full_name = ((profile.sheet or {}).get("basics") or {}).get("name") or ""
    surname = split_name(full_name)[1]
    ext = doc.original_name.rsplit(".", 1)[-1] if "." in doc.original_name else "bin"
    doc.archive_name = archive_name(doc.category, doc.doc_type, surname, doc.side, doc.expiry, ext)


def run_analyze(payload: dict) -> dict:
    from searchjob.core.db import engine

    with Session(engine) as session:
        doc = session.get(Document, uuid.UUID(payload["document_id"]))
        if doc is None:
            return {"skipped": True}
        doc.phase, doc.progress = "analisi AI", 60
        session.add(doc)
        session.commit()
        tasks.report(60, f"Analizzo {doc.original_name} e preparo i dati per il profilo")
        added = 0
        try:
            added = analyze_document(session, doc)
        except Exception as exc:  # l'utente vede il motivo e può rianalizzare
            session.rollback()
            doc = session.get(Document, uuid.UUID(payload["document_id"]))
            assert doc is not None
            doc.status, doc.status_message = "da_verificare", f"Analisi non riuscita: {exc}"
        doc.phase, doc.progress = ("fatto", 100) if doc.status == "analizzato" else ("da verificare", 100)
        session.add(doc)
        session.commit()
        if added:
            auto_accept.schedule_checks(doc.profile_id)
        return {"status": doc.status}


class ProposalHandled(Exception):
    """La proposta non è più in attesa (già accettata o rifiutata, anche da un altro clic)."""


def _claim(session: Session, proposal: Proposal, status: str) -> None:
    """Cambia stato solo se la proposta è ancora in attesa, in un'unica UPDATE: un doppio clic agisce una volta."""
    result = session.execute(update(Proposal).where(Proposal.id == proposal.id, Proposal.status == "in_attesa")  # type: ignore[arg-type]
                             .values(status=status))
    if result.rowcount != 1:  # type: ignore[attr-defined]
        session.rollback()
        raise ProposalHandled


def accept_proposal(session: Session, proposal: Proposal) -> Profile:
    _claim(session, proposal, "accettata")
    profile = session.get(Profile, proposal.profile_id)
    assert profile is not None
    sheet = apply_patch(Sheet.model_validate(profile.sheet or {}), Patch.model_validate(proposal.patch))
    profile.sheet = sheet.model_dump(mode="json", exclude_none=True)
    proposal.status = "accettata"
    session.add_all([profile, proposal])
    session.commit()
    session.refresh(profile)
    auto_accept.schedule_checks(profile.id)  # controllo del profilo e CV aggiornato
    return profile


def reject_proposal(session: Session, proposal: Proposal) -> None:
    _claim(session, proposal, "rifiutata")
    proposal.status = "rifiutata"
    session.add(proposal)
    session.commit()


tasks.register("document.analyze", run_analyze, lane="interactive")
