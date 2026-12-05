"""Allegati degli annunci (spec JS e formati §6): «Cerca allegati» legge la pagina dell'annuncio e ne tiene i link
(in `Job.data["attachments"]`, così il salvataggio non rilegge la pagina e accetta solo quei link); «Salva nei
documenti» scarica un file su richiesta, lo controlla (`filecheck`) e lo salva cifrato con categoria `annuncio`.
Ogni lettura passa da `manual.fetch_response`: robots.txt, ritmo per dominio, portali esclusi, niente rete di casa,
10 MB al massimo. Il file resta sul PC; non va a nessuna AI."""

import uuid
from dataclasses import asdict
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, col, or_, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core.errors import friendly
from searchjob.core.vault import VaultLocked, vault
from searchjob.documents.attachments import Link, file_name, find_links
from searchjob.documents.filecheck import ALLOWED, UnsafeFile, check
from searchjob.documents.ingest import ingest_upload
from searchjob.documents.models import JOB_FILE, Document
from searchjob.documents.readers import filetype
from searchjob.jobs import manual
from searchjob.jobs.limits import limits
from searchjob.jobs.models import Job
from searchjob.profiles.models import Profile, get_owned_profile

router = APIRouter(tags=["job_attachments"])

NO_URL = "L'annuncio non ha un link: non ci sono allegati da cercare"
NOT_LISTED = "Questo allegato non è tra quelli trovati nella pagina dell'annuncio: cerca di nuovo gli allegati"
LOCKED = "Sblocca la cassaforte per salvare i documenti"


class JobAttachment(BaseModel):
    url: str | None = None  # None: file salvato prima, il link non è più nell'elenco
    name: str
    label: str | None = None
    document_id: uuid.UUID | None = None  # già nei documenti


class JobAttachmentsOut(BaseModel):
    searched: bool
    items: list[JobAttachment]


class JobAttachmentSaveIn(BaseModel):
    url: str = Field(max_length=2000)


def _owned_job(session: Session, user: Any, profile_id: uuid.UUID, job_id: uuid.UUID) -> tuple[Profile, Job]:
    profile = get_owned_profile(session, user, profile_id)
    job = session.get(Job, job_id)
    if job is None or job.profile_id != profile.id:
        raise HTTPException(404, "Annuncio non trovato")
    return profile, job


def _stored(job: Job) -> list[dict[str, Any]] | None:
    found = (job.data or {}).get("attachments")
    return found if isinstance(found, list) else None


def _out(session: Session, job: Job) -> JobAttachmentsOut:
    stored = _stored(job)
    ids = [uuid.UUID(a["document_id"]) for a in stored or [] if a.get("document_id")]
    docs = session.exec(select(Document).where(Document.profile_id == job.profile_id,
                                               or_(col(Document.job_id) == job.id, col(Document.id).in_(ids)))).all()
    by_id = {d.id: d for d in docs}
    items, used = [], set()
    for a in stored or []:  # abbinati per documento, mai per nome: due link possono avere lo stesso nome di file
        saved = uuid.UUID(a["document_id"]) if a.get("document_id") else None
        doc_id = saved if saved in by_id else None
        used.add(doc_id)
        items.append(JobAttachment(url=a["url"], name=a["name"], label=a.get("label"), document_id=doc_id))
    items += [JobAttachment(name=d.original_name, document_id=d.id) for d in docs
              if d.job_id == job.id and d.id not in used]
    return JobAttachmentsOut(searched=stored is not None, items=items)


def _client() -> httpx.Client:
    return httpx.Client(timeout=20, headers={"User-Agent": manual.USER_AGENT})


def _fetch(session: Session, url: str) -> httpx.Response:
    """Una lettura con le regole di Fonti intelligenti; l'errore arriva all'utente in chiaro (sull'allegato)."""
    lim = limits(session)
    try:
        with _client() as client:
            return manual.fetch_response(url, client, respect_robots=lim.respect_robots, lim=lim)
    except PermissionError as exc:  # robots.txt, portale escluso, rete di casa: messaggi già in italiano
        raise HTTPException(422, str(exc) if type(exc) is PermissionError else friendly(exc)) from None
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, friendly(exc)) from None
    except (httpx.HTTPError, ValueError) as exc:  # sito che non risponde, file oltre 10 MB, indirizzo non valido
        raise HTTPException(502, friendly(exc)) from None  # testi di librerie mai all'utente


@router.get("/profiles/{profile_id}/jobs/{job_id}/attachments", response_model=JobAttachmentsOut)
def job_attachments(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep,
                    user: CurrentUser) -> JobAttachmentsOut:
    """Allegati già cercati e quelli salvati, senza leggere il sito."""
    _, job = _owned_job(session, user, profile_id, job_id)
    return _out(session, job)


@router.post("/profiles/{profile_id}/jobs/{job_id}/attachments/search", response_model=JobAttachmentsOut)
def search_job_attachments(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep,
                           user: CurrentUser) -> JobAttachmentsOut:
    _, job = _owned_job(session, user, profile_id, job_id)
    if not job.url:
        raise HTTPException(422, NO_URL)
    response = _fetch(session, job.url)
    kind = filetype.detect(response.content) or filetype.from_content_type(response.headers.get("content-type", ""))
    ext = {".ole": ".doc"}.get(kind or "", kind or "")
    if ext in ALLOWED:  # il link dell'annuncio è già un file (bando in PDF): è il suo unico allegato
        links = [Link(url=job.url, name=file_name(job.url) or f"annuncio{ext}", label="File dell'annuncio")]
    elif kind:  # programma, archivio o altro file che non si salva
        links = []
    else:
        links = find_links(response.text, str(response.url))
    before = {a.get("url"): a.get("document_id") for a in _stored(job) or [] if a.get("document_id")}
    found = [{**asdict(link), **({"document_id": before[link.url]} if link.url in before else {})} for link in links]
    job.data = {**(job.data or {}), "attachments": found}  # cercare di nuovo non perde i file già salvati
    session.add(job)
    session.commit()
    session.refresh(job)
    return _out(session, job)


@router.post("/profiles/{profile_id}/jobs/{job_id}/attachments/save", response_model=JobAttachment)
def save_job_attachment(profile_id: uuid.UUID, job_id: uuid.UUID, body: JobAttachmentSaveIn, session: SessionDep,
                        user: CurrentUser) -> JobAttachment:
    profile, job = _owned_job(session, user, profile_id, job_id)
    stored = _stored(job) or []
    item = next((a for a in stored if a.get("url") == body.url), None)
    if item is None:
        raise HTTPException(422, NOT_LISTED)
    known = next((i for i in _out(session, job).items if i.url == body.url and i.document_id), None)
    if known:  # già salvato: niente seconda lettura del sito
        return known
    if not vault.is_unlocked:
        raise HTTPException(409, LOCKED)
    data = _fetch(session, item["url"]).content
    try:
        check(data, item["name"])
        doc = ingest_upload(session, profile, item["name"], data, category=JOB_FILE, job_id=job.id)
    except UnsafeFile as exc:
        raise HTTPException(422, str(exc)) from None
    except VaultLocked:
        raise HTTPException(409, LOCKED) from None
    if doc.job_id == job.id:  # un file uguale già in archivio con una sua categoria non entra tra gli allegati
        job.data = {**(job.data or {}), "attachments": [{**a, "document_id": str(doc.id)} if a is item else a
                                                        for a in stored]}
        session.add(job)
        session.commit()
    return JobAttachment(url=item["url"], name=item["name"], label=item.get("label"), document_id=doc.id)
