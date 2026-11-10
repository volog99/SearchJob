"""Lettera di presentazione del profilo (spec Fase 9 §5): stato, generazione al clic, modifica, adattamento, PDF."""

import html
import uuid
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.applications import profile_letter as pl
from searchjob.cv.fidelity import FidelityError
from searchjob.jobs.models import Job
from searchjob.profiles.models import get_owned_profile
from searchjob.profiles.sheet import Sheet

router = APIRouter(tags=["letters"])


class LetterState(BaseModel):
    letter: pl.ProfileLetter | None
    adapted: list[pl.ProfileLetter]
    has_data: bool
    outdated: bool
    cap_reached: bool
    estimate_eur: float


class LetterText(BaseModel):
    text: str = Field(max_length=10000)


class AdaptIn(BaseModel):
    job_id: uuid.UUID


def _ai_errors[T](fn: Callable[[], T]) -> T:
    try:
        return fn()
    except AllModelsFailed:
        raise HTTPException(502, "AI non disponibile: collega un provider in Impostazioni › AI") from None
    except FidelityError as exc:
        raise HTTPException(409, f"La lettera conteneva fatti non presenti nel profilo ({exc}): riprova"[:400]) from None


@router.get("/profiles/{profile_id}/letter", response_model=LetterState)
def state(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> dict[str, Any]:
    return pl.letter_status(session, get_owned_profile(session, user, profile_id))


@router.post("/profiles/{profile_id}/letter/generate", response_model=pl.ProfileLetter)
def generate(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> pl.ProfileLetter:
    """Al clic: non conta nel tetto delle chiamate automatiche."""
    profile = get_owned_profile(session, user, profile_id)
    if not pl.has_data(Sheet.model_validate(profile.sheet or {})):
        raise HTTPException(409, "Carica un documento o compila la scheda: la lettera usa solo i tuoi dati")
    return _ai_errors(lambda: pl.write_general(session, profile))


@router.put("/profiles/{profile_id}/letter", response_model=pl.ProfileLetter)
def edit(profile_id: uuid.UUID, body: LetterText, session: SessionDep, user: CurrentUser) -> pl.ProfileLetter:
    return pl.save_text(session, get_owned_profile(session, user, profile_id), body.text)


@router.post("/profiles/{profile_id}/letter/adapt", response_model=pl.ProfileLetter)
def adapt(profile_id: uuid.UUID, body: AdaptIn, session: SessionDep, user: CurrentUser) -> pl.ProfileLetter:
    profile = get_owned_profile(session, user, profile_id)
    job = session.get(Job, body.job_id)
    if job is None or job.profile_id != profile.id:
        raise HTTPException(404, "Annuncio non trovato")
    return _ai_errors(lambda: pl.adapt(session, profile, job))


@router.get("/letters/{letter_id}/pdf")
def pdf(letter_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Response:
    from searchjob.cv.render import html_to_pdf

    letter = session.get(pl.ProfileLetter, letter_id)
    if letter is None:
        raise HTTPException(404, "Lettera non trovata")
    get_owned_profile(session, user, letter.profile_id)
    body = "".join(f"<p>{html.escape(p).replace(chr(10), '<br>')}</p>" for p in letter.text.split("\n\n"))
    page = ("<html><head><meta charset='utf-8'><style>body{font-family:sans-serif;font-size:11pt;"
            f"line-height:1.5;margin:2.5cm}}</style></head><body>{body}</body></html>")
    return Response(html_to_pdf(page), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="Lettera_di_presentazione.pdf"'})
