"""Fronte e retro di un documento d'identità uniti da soli (spec Fase 11 §B.4); si separano sempre a mano."""

import uuid
from datetime import datetime, timedelta

from sqlmodel import Session, col, select

from searchjob.documents.models import Document

WINDOW = timedelta(minutes=15)  # «caricati insieme»
GENERIC = "Documento d'identità"


def _naive(when: datetime) -> datetime:
    return when.replace(tzinfo=None)


def _same_type(a: str | None, b: str | None) -> bool:
    return a == b or GENERIC in (a, b)


def _is_back(doc: Document, other: Document) -> bool:
    """Il retro è quello con la MRZ; se non decide, quello con meno testo."""
    mine, theirs = doc.extracted or {}, other.extracted or {}
    if bool(mine.get("mrz")) != bool(theirs.get("mrz")):
        return bool(mine.get("mrz"))
    return int(mine.get("len") or 0) < int(theirs.get("len") or 0)


def auto_pair(session: Session, doc: Document) -> Document | None:
    """Unisce `doc` all'altro lato caricato da poco; restituisce l'altro lato, o None."""
    candidates = session.exec(select(Document).where(
        Document.profile_id == doc.profile_id, Document.category == "identita", Document.id != doc.id,
        col(Document.group_id).is_(None), col(Document.side).is_(None))
        .order_by(col(Document.created_at).desc())).all()
    other = next((c for c in candidates if _same_type(c.doc_type, doc.doc_type)
                  and abs(_naive(c.created_at) - _naive(doc.created_at)) <= WINDOW), None)
    if other is None:
        return None
    back = _is_back(doc, other)
    group = uuid.uuid4()
    doc.group_id = other.group_id = group
    doc.side, other.side = ("retro", "fronte") if back else ("fronte", "retro")
    if doc.doc_type == GENERIC:
        doc.doc_type = other.doc_type
    elif other.doc_type == GENERIC:
        other.doc_type = doc.doc_type
    session.add_all([doc, other])
    return other
