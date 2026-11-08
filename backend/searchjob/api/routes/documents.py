import uuid
from datetime import date, datetime

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core.vault import VaultLocked
from searchjob.documents.ingest import ingest_upload
from searchjob.documents.models import Document
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["documents"])
MAX_UPLOAD = 25 * 1024 * 1024


class DocumentPublic(BaseModel):
    id: uuid.UUID
    original_name: str
    archive_name: str | None
    category: str | None
    doc_type: str | None
    side: str | None
    group_id: uuid.UUID | None
    expiry: date | None
    status: str
    status_message: str | None
    created_at: datetime


@router.post("/profiles/{profile_id}/documents", response_model=list[DocumentPublic])
async def upload_documents(profile_id: uuid.UUID, files: list[UploadFile], session: SessionDep,
                           user: CurrentUser) -> list[Document]:
    profile = get_owned_profile(session, user, profile_id)
    out = []
    for upload in files:
        data = await upload.read()
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, f"{upload.filename}: file troppo grande (max 25 MB)")
        try:
            out.append(ingest_upload(session, profile, upload.filename or "documento", data))
        except VaultLocked:
            raise HTTPException(409, "Sblocca la cassaforte per caricare documenti")
    return out


@router.get("/profiles/{profile_id}/documents", response_model=list[DocumentPublic])
def list_documents(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Document]:
    profile = get_owned_profile(session, user, profile_id)
    return list(session.exec(select(Document).where(Document.profile_id == profile.id)
                             .order_by(Document.created_at.desc())).all())  # type: ignore[attr-defined]
