"""Versioni del CV generato (R6, F43): Duplica ed Elimina, ciascuna con i propri file."""

import uuid
from typing import Any

from sqlmodel import Session, func, select

from searchjob.core.files import read_file
from searchjob.cv.models import GeneratedCV
from searchjob.cv.render import _store
from searchjob.documents.manage import delete_document
from searchjob.documents.models import Document


def owned_version(session: Session, profile: Any, cv_id: uuid.UUID) -> GeneratedCV | None:
    cv = session.get(GeneratedCV, cv_id)
    return cv if cv is not None and cv.profile_id == profile.id else None


def _copy_name(name: str) -> str:
    stem, dot, ext = name.rpartition(".")
    return f"{stem} (copia){dot}{ext}" if dot else f"{name} (copia)"


def duplicate_version(session: Session, profile: Any, cv: GeneratedCV) -> GeneratedCV:
    """Nuova versione con copie cifrate dei file: si può cambiare o cancellare senza toccare l'originale."""
    version = 1 + (session.exec(select(func.max(GeneratedCV.version)).where(
        GeneratedCV.profile_id == profile.id, GeneratedCV.style == cv.style)).one() or 0)
    ids: dict[str, uuid.UUID | None] = {}
    for field in ("pdf_document_id", "docx_document_id"):
        source = session.get(Document, getattr(cv, field)) if getattr(cv, field) else None
        ids[field] = (_store(session, profile.id, read_file(source.storage_path), _copy_name(source.original_name),
                             source.mime or "application/octet-stream").id if source is not None else None)
    copy = GeneratedCV(profile_id=profile.id, style=cv.style, lang=cv.lang, version=version, job_id=cv.job_id,
                       purpose=cv.purpose, sheet_hash=cv.sheet_hash, report=dict(cv.report or {}), **ids)
    session.add(copy)
    session.commit()
    session.refresh(copy)
    return copy


def delete_version(session: Session, cv: GeneratedCV) -> None:
    """Cancella la versione e i suoi file (può sollevare `DocumentInUse` se un invio li aspetta ancora)."""
    cv_id = cv.id
    for doc_id in (cv.pdf_document_id, cv.docx_document_id):
        doc = session.get(Document, doc_id) if doc_id else None
        if doc is not None:
            delete_document(session, doc, keep_data=True)
    left = session.get(GeneratedCV, cv_id)
    if left is not None:
        session.delete(left)
    session.commit()
