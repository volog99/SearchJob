"""API dell'affinità in locale: stato del modello, scaricamento su richiesta, annunci simili."""

import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from searchjob.affinity import model, skills
from searchjob.affinity.service import similar
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core import tasks
from searchjob.jobs import service as jobs_api
from searchjob.jobs.models import Job
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["affinity"])
tasks.register("affinita.scarica", model.download, lane="downloads")
tasks.register_periodic(model.release_idle)


class AffinityStatus(BaseModel):
    available: bool
    size_mb: int


class SimilarJob(BaseModel):
    id: str
    title: str
    company: str = ""
    affinity: int
    duplicate: bool = False


@router.get("/affinity/status", response_model=AffinityStatus)
def affinity_status(_user: CurrentUser) -> AffinityStatus:
    return AffinityStatus(available=model.available(), size_mb=model.size_mb())


@router.post("/affinity/download", response_model=tasks.Task)
def affinity_download(_user: CurrentUser) -> tasks.Task:
    """Scarica il modello (circa 500 MB) una sola volta: arriva solo il modello, nessun dato esce dal PC."""
    return tasks.submit("affinita.scarica", {})


@router.get("/esco/status", response_model=jobs_api.EscoStatus)
def esco_status(_user: CurrentUser) -> jobs_api.EscoStatus:
    """Dati ESCO sul PC: mancanti, in scaricamento (con la percentuale), pronti o fermi per un errore."""
    return jobs_api.esco_status()


@router.post("/esco/download", response_model=jobs_api.EscoStatus)
def esco_download(_user: CurrentUser) -> jobs_api.EscoStatus:
    """Scarica i dati ESCO (pubblici) dalla Commissione europea, una volta sola: nessun dato dell'utente esce."""
    return jobs_api.start_esco_download()


@router.get("/profiles/{profile_id}/jobs/{job_id}/similar", response_model=list[SimilarJob])
def similar_jobs(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[SimilarJob]:
    profile = get_owned_profile(session, user, profile_id)
    job = session.get(Job, job_id)
    if job is None or job.profile_id != profile.id:
        raise HTTPException(404, "Annuncio non trovato")
    return [SimilarJob(**r) for r in similar(session, job.id)]


@router.get("/profiles/{profile_id}/skill-demand", response_model=skills.SkillDemandView)
def skill_demand(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> skills.SkillDemandView:
    """Competenze più richieste negli annunci raccolti, con quelle che il profilo ha già (tutto sul PC)."""
    return skills.demand_view(session, get_owned_profile(session, user, profile_id))


@router.post("/profiles/{profile_id}/skill-demand/prepare", response_model=skills.SkillDemandView)
def skill_demand_prepare(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> skills.SkillDemandView:
    """Prepara in background vettori ESCO e lettura degli annunci (anche «Riprova» dopo un errore)."""
    return skills.prepare(session, get_owned_profile(session, user, profile_id))
