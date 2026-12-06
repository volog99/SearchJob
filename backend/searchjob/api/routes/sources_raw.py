"""Dati grezzi delle fonti (spec js-formati §6): elenco, download (JSON nostro o HAR) e cancellazione.

Contengono pagine di siti di terzi, già ripulite dei contatti: le vede solo il proprietario del profilo, nemmeno
l'amministratore (a differenza di `get_owned_profile`). Un dato che non c'è, scaduto o di un altro è sempre 404."""

import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.api.routes import sources_learn
from searchjob.jobs import rawdata
from searchjob.jobs.models import Source
from searchjob.models import Message
from searchjob.profiles.models import Profile

router = APIRouter(tags=["sources"])
router.include_router(sources_learn.router)  # «Impara un sito» (F56), registrato da qui per non toccare `api/main.py`
NOT_FOUND = "Nessun dato grezzo per questa fonte: si salvano solo le pagine lette col browser, per 7 giorni"


class SourceRawOut(BaseModel):
    source_id: uuid.UUID
    saved_at: datetime
    size: int


def _own_profile(session: Session, user: Any, profile_id: uuid.UUID) -> Profile:
    profile = session.get(Profile, profile_id)
    if profile is None or profile.owner_id != user.id:
        raise HTTPException(404, "Profilo non trovato")
    return profile


def _own_source(session: Session, user: Any, source_id: uuid.UUID) -> Source:
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(404, NOT_FOUND)
    profile = session.get(Profile, source.profile_id)
    if profile is None or profile.owner_id != user.id:
        raise HTTPException(404, NOT_FOUND)
    return source


@router.get("/profiles/{profile_id}/sources/raw", response_model=list[SourceRawOut])
def list_raw_data(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[SourceRawOut]:
    """Fonti del profilo con dati grezzi dell'ultimo giro (quelli più vecchi di 7 giorni si cancellano qui)."""
    profile = _own_profile(session, user, profile_id)
    rawdata.purge()
    ids = session.exec(select(Source.id).where(col(Source.profile_id) == profile.id)).all()
    return [SourceRawOut(source_id=sid, **found) for sid in ids if (found := rawdata.info(sid)) is not None]


@router.get("/sources/{source_id}/raw", response_class=Response,
            responses={200: {"content": {"application/json": {}}}})
def download_raw_data(source_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                      fmt: Literal["json", "har"] = "json") -> Response:
    """JSON nostro (pagina, stato JavaScript e risposte già ripulite) o HAR per gli strumenti del browser."""
    source = _own_source(session, user, source_id)
    data = rawdata.read(source.id)
    if data is None:
        raise HTTPException(404, NOT_FOUND)
    try:
        body = rawdata.to_har(data) if fmt == "har" else data
    except (ValueError, TypeError, AttributeError, KeyError):  # file rovinato a mano o da un disco pieno
        raise HTTPException(404, NOT_FOUND) from None
    name = f"dati-grezzi-{source.id.hex[:8]}.{fmt}"
    return Response(body, media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.delete("/sources/{source_id}/raw", response_model=Message)
def delete_raw_data(source_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    source = _own_source(session, user, source_id)
    if not rawdata.delete(source.id):
        raise HTTPException(404, NOT_FOUND)
    return Message(message="Dati grezzi cancellati")
