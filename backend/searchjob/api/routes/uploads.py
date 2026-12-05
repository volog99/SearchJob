"""Riepilogo di un caricamento per la finestra «Dati trovati» (spec Fase 11 §C)."""

import uuid
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel
from sqlmodel import col, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.api.routes.documents import DocumentPublic
from searchjob.documents.models import Document
from searchjob.profiles.models import get_owned_profile
from searchjob.profiles.proposals import Proposal

router = APIRouter(tags=["documents"])
FINAL = ("analizzato", "da_verificare", "errore", "da_confermare")  # finita, o ferma fino al clic dell'utente


class FoundItem(BaseModel):
    id: uuid.UUID
    status: str
    patch: dict[str, Any]
    conflict: list[dict[str, Any]] | None = None


class UploadedDocument(DocumentPublic):
    proposals: list[FoundItem] = []


class UploadSummary(BaseModel):
    done: bool
    documents: list[UploadedDocument]


class LatestUpload(BaseModel):
    batch: uuid.UUID | None


@router.get("/profiles/{profile_id}/uploads/latest", response_model=LatestUpload)
def latest_upload(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> LatestUpload:
    profile = get_owned_profile(session, user, profile_id)
    doc = session.exec(select(Document).where(Document.profile_id == profile.id,
                                              col(Document.upload_batch).is_not(None))
                       .order_by(col(Document.created_at).desc())).first()
    return LatestUpload(batch=doc.upload_batch if doc else None)


@router.get("/profiles/{profile_id}/uploads/{batch}", response_model=UploadSummary)
def upload_summary(profile_id: uuid.UUID, batch: uuid.UUID, session: SessionDep, user: CurrentUser) -> UploadSummary:
    profile = get_owned_profile(session, user, profile_id)
    docs = session.exec(select(Document).where(Document.profile_id == profile.id, Document.upload_batch == batch)
                        .order_by(col(Document.created_at))).all()
    ids = [d.id for d in docs]
    by_doc: dict[uuid.UUID, list[FoundItem]] = {}
    for p in session.exec(select(Proposal).where(col(Proposal.document_id).in_(ids))
                          .order_by(col(Proposal.created_at))).all():
        by_doc.setdefault(p.document_id, []).append(  # type: ignore[arg-type]
            FoundItem(id=p.id, status=p.status, patch=p.patch, conflict=p.conflict))
    out = [UploadedDocument.model_validate(d).model_copy(update={"proposals": by_doc.get(d.id, [])}) for d in docs]
    return UploadSummary(done=all(d.status in FINAL for d in docs), documents=out)
