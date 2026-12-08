"""Vista Concorsi (spec funzioni prima del collaudo §2.8, T9): elenco con i requisiti confrontati in locale, PDF del
bando caricato a mano e «Leggi i requisiti con l'AI» al clic. «Segui» usa lo stato dell'annuncio (`/jobs/{id}/status`)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, UploadFile

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.jobs import concorsi
from searchjob.jobs.concorsi import ConcorsiFilters, ConcorsoRow
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["concorsi"])
MAX_PDF = 15 * 1024 * 1024
NOT_FOUND = "Concorso non trovato"


@router.get("/profiles/{profile_id}/concorsi", response_model=list[ConcorsoRow])
def list_concorsi(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                  filters: Annotated[ConcorsiFilters, Query()]) -> list[ConcorsoRow]:
    return concorsi.list_concorsi(session, get_owned_profile(session, user, profile_id), filters)


@router.post("/profiles/{profile_id}/concorsi/{job_id}/bando", response_model=ConcorsoRow)
def upload_bando(profile_id: uuid.UUID, job_id: uuid.UUID, file: UploadFile, session: SessionDep,
                 user: CurrentUser) -> ConcorsoRow:
    """Il PDF scaricato dall'utente si legge sul PC con le regole e non si conserva: restano requisiti e testo."""
    profile = get_owned_profile(session, user, profile_id)
    data = file.file.read(MAX_PDF + 1)  # `def` (SE-4): lettura e database nel pool di thread
    if len(data) > MAX_PDF:
        raise HTTPException(413, "PDF troppo grande (max 15 MB)")
    try:
        return concorsi.read_pdf(session, profile, job_id, data)
    except LookupError:
        raise HTTPException(404, NOT_FOUND) from None
    except concorsi.ConcorsoError as exc:
        raise HTTPException(422, str(exc)) from None


@router.post("/profiles/{profile_id}/concorsi/{job_id}/requisiti-ai", response_model=ConcorsoRow)
def read_requirements_with_ai(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep,
                              user: CurrentUser) -> ConcorsoRow:
    """Solo al clic e una volta per bando: all'AI va il testo del bando, il confronto resta sul PC."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        return concorsi.read_with_ai(session, profile, job_id)
    except LookupError:
        raise HTTPException(404, NOT_FOUND) from None
    except concorsi.ConcorsoError as exc:
        raise HTTPException(422, str(exc)) from None
    except AllModelsFailed:
        raise HTTPException(502, "AI non disponibile: leggi i requisiti sul bando o carica il PDF") from None
