import uuid
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import select

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core.vault import VaultLocked
from searchjob.cv import FidelityError
from searchjob.cv.ats import AtsReport, ats_report, target_from_job, target_from_text
from searchjob.cv.models import GeneratedCV
from searchjob.cv.privacy_clause import needs_clause
from searchjob.cv.refresh import cv_status
from searchjob.cv.render import generate_cv
from searchjob.cv.translate import translate_sheet
from searchjob.jobs.models import Job
from searchjob.profiles import Sheet
from searchjob.profiles.models import get_owned_profile
from searchjob.settings.service import get_settings

router = APIRouter(tags=["cv"])


class CvIn(BaseModel):
    style: Literal["ats", "moderno", "europass", "stampa"] = "moderno"
    lang: Literal["it", "en"] = "it"


@router.post("/profiles/{profile_id}/cv", response_model=GeneratedCV)
def create_cv(profile_id: uuid.UUID, body: CvIn, session: SessionDep, user: CurrentUser) -> GeneratedCV:
    profile = get_owned_profile(session, user, profile_id)
    sheet = Sheet.model_validate(profile.sheet or {})
    privacy = needs_clause("", get_settings(session).privacy_clause)  # senza annuncio conta solo «sempre»
    try:
        if body.lang == "en":
            sheet = translate_sheet(session, profile, sheet)
        return generate_cv(session, profile, body.style, body.lang, sheet=sheet, privacy=privacy)
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per generare il CV")
    except FidelityError as exc:
        raise HTTPException(409, f"Serve intervento: la traduzione non è fedele ({exc})"[:400]) from None
    except AllModelsFailed:
        raise HTTPException(502, "AI non disponibile: la versione inglese richiede un provider AI attivo") from None


class AtsIn(BaseModel):
    job_id: uuid.UUID | None = None
    text: str | None = Field(default=None, max_length=50_000)


@router.post("/profiles/{profile_id}/cv/ats", response_model=AtsReport)
def ats(profile_id: uuid.UUID, body: AtsIn, session: SessionDep, user: CurrentUser) -> AtsReport:
    """Come vede il CV un filtro online per questo annuncio (salvato o incollato), senza AI."""
    profile = get_owned_profile(session, user, profile_id)
    if body.job_id:
        job = session.get(Job, body.job_id)
        if job is None or job.profile_id != profile.id:
            raise HTTPException(404, "Annuncio non trovato")
        target = target_from_job(job.data or {})
        if not target.keywords and job.raw_text:
            target = target_from_text(job.raw_text).model_copy(update={"title": target.title})
    elif body.text and body.text.strip():
        target = target_from_text(body.text)
    else:
        raise HTTPException(422, "Scegli un annuncio salvato o incolla il testo dell'annuncio")
    return ats_report(Sheet.model_validate(profile.sheet or {}), target)


@router.get("/profiles/{profile_id}/cv", response_model=list[GeneratedCV])
def list_cv(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[GeneratedCV]:
    profile = get_owned_profile(session, user, profile_id)
    return list(session.exec(select(GeneratedCV).where(GeneratedCV.profile_id == profile.id)
                             .order_by(GeneratedCV.created_at.desc())).all())  # type: ignore[attr-defined]


class CvStatus(BaseModel):
    cv: GeneratedCV | None
    outdated: bool


@router.get("/profiles/{profile_id}/cv/status", response_model=CvStatus)
def status(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> dict[str, Any]:
    """L'ultimo CV generale e se la scheda è cambiata dopo («Visualizza CV», «non aggiornato»)."""
    return cv_status(session, get_owned_profile(session, user, profile_id))
