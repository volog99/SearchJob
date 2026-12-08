import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field, model_validator
from sqlmodel import Session, col, or_, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.commute import fuel
from searchjob.commute.fuel import FuelAverage
from searchjob.commute.service import CommuteOut, commute_for, minutes_for
from searchjob.core import tasks
from searchjob.documents.models import RESERVED, Document
from searchjob.jobs import (
    freshness,  # anche il salvataggio periodico delle etichette di età
    learning,
    manual,  # noqa: F401  (registra il task job.import)
    search,
    vote_from_score,
)
from searchjob.jobs.export import export_jobs
from searchjob.jobs.models import (
    Job,
    JobContact,
    JobMatch,
    JobPosting,
    SearchRun,
    is_listing,
)
from searchjob.jobs.photo import (
    MAX_PHOTO_BYTES,
    NEEDS_CONFIRMATION,
    NOT_A_PHOTO,
    UNREADABLE,
    cloud_possible,
    is_photo,
    photo_text,
)
from searchjob.jobs.score import home_score
from searchjob.jobs.vat import (
    ALBO_URL,
    VatCheck,
    agency_name,
    cached_check,
    check_vat,
    find_vat,
    name_differs,
)
from searchjob.profiles.models import get_owned_profile
from searchjob.useractions.service import record as record_action

router = APIRouter(tags=["jobs"])
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class JobIn(BaseModel):
    url: str | None = None
    text: str | None = Field(default=None, max_length=200_000)
    jsonld: list[Annotated[str, Field(max_length=100_000)]] | None = Field(default=None, max_length=20)  # dal bookmarklet

    @model_validator(mode="after")
    def _one(self) -> JobIn:
        if not (self.url or (self.text or "").strip()):
            raise ValueError("Indica il link o incolla il testo dell'annuncio")
        return self


class JobWithMatch(BaseModel):
    job: Job
    match: JobMatch | None
    commute_minutes: int | None = None  # tempo di viaggio già calcolato (filtro «entro N minuti»); None = non calcolato
    vote: int | None = None  # voto 1-10 derivato dal punteggio (una funzione sola, `jobs.vote`); None = non valutato
    home_score: int | None = None  # punteggio per l'ordine «Migliori vicino a casa» (F9)


class JobStatusIn(BaseModel):
    status: Literal["nuovo", "salvato", "scartato"]
    reason: Literal["troppo lontano", "stipendio", "ruolo", "azienda", "altro"] | None = None
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _reason_for_discard(self) -> JobStatusIn:
        if self.status == "scartato" and not self.reason:
            raise ValueError("Indica il motivo dello scarto")
        return self


@router.post("/profiles/{profile_id}/jobs", response_model=tasks.Task)
def add_job(profile_id: uuid.UUID, body: JobIn, session: SessionDep, user: CurrentUser) -> tasks.Task:
    profile = get_owned_profile(session, user, profile_id)
    return tasks.submit("job.import", {"profile_id": str(profile.id), "url": body.url, "text": body.text,
                                       "jsonld": body.jsonld})


@router.post("/profiles/{profile_id}/jobs/photo", response_model=tasks.Task)
def add_job_photo(profile_id: uuid.UUID, file: UploadFile, session: SessionDep, user: CurrentUser,
                  cloud: bool = False) -> tasks.Task:
    """«Foto dell'annuncio» (F28): si legge la foto sul PC e il testo va all'analisi come un annuncio incollato.
    `cloud=true` (conferma dell'utente, ogni volta) permette a un modello cloud con la visione di leggerla."""
    profile = get_owned_profile(session, user, profile_id)
    data = file.file.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(413, "La foto è troppo grande (massimo 10 MB)")
    if not is_photo(data):
        raise HTTPException(422, NOT_A_PHOTO)
    try:
        text = photo_text(session, profile, data, cloud_ok=cloud).strip()
    except ValueError as exc:  # messaggi in italiano dei lettori
        raise HTTPException(422, str(exc)) from None
    if not text and not cloud and cloud_possible(session, profile):
        raise HTTPException(409, NEEDS_CONFIRMATION)
    if not text:
        raise HTTPException(422, UNREADABLE)
    return tasks.submit("job.import", {"profile_id": str(profile.id), "url": None, "text": text, "jsonld": None})


@router.get("/profiles/{profile_id}/jobs", response_model=list[JobWithMatch])
def list_jobs(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[JobWithMatch]:
    profile = get_owned_profile(session, user, profile_id)
    jobs = session.exec(select(Job).where(Job.profile_id == profile.id, is_listing())).all()
    minutes = minutes_for(session, profile, {j.id: JobPosting.model_validate(j.data or {}) for j in jobs})
    matches = freshness.fresh_matches(session, jobs)  # etichette di età ricalcolate su copie: la GET non scrive
    out = [JobWithMatch(job=j, match=matches.get(j.id), commute_minutes=minutes.get(j.id),
                        vote=vote_from_score(m.score) if (m := matches.get(j.id)) else None,
                        home_score=home_score(m.score, minutes.get(j.id)) if m else None)
           for j in jobs]  # le spontanee non sono annunci
    return sorted(out, key=lambda x: -(x.match.score if x.match else -1))


@router.get("/commute/fuel-prices", response_model=list[FuelAverage])
def fuel_prices(session: SessionDep, _: CurrentUser) -> list[FuelAverage]:
    """Medie nazionali MASE della settimana: suggerimento nel campo «Prezzo carburante» delle Preferenze."""
    return [a for f in ("benzina", "gasolio", "gpl", "metano") if (a := fuel.average(session, f))]


@router.get("/profiles/{profile_id}/jobs/{job_id}/commute", response_model=CommuteOut)
def job_commute(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> CommuteOut:
    """Tragitto già salvato per la scheda annuncio; se manca, `pending` e lo calcola il POST."""
    return _commute(profile_id, job_id, session, user, read_only=True)


@router.post("/profiles/{profile_id}/jobs/{job_id}/commute", response_model=CommuteOut)
def compute_commute(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> CommuteOut:
    """Tragitto reale (spec Tragitto reale §3): calcola e salva il percorso che manca."""
    return _commute(profile_id, job_id, session, user, read_only=False)


def _commute(profile_id: uuid.UUID, job_id: uuid.UUID, session: Session, user: CurrentUser,
             *, read_only: bool) -> CommuteOut:
    profile = get_owned_profile(session, user, profile_id)
    job = session.get(Job, job_id)
    if job is None or job.profile_id != profile.id:
        raise HTTPException(404, "Annuncio non trovato")
    return commute_for(session, profile, JobPosting.model_validate(job.data or {}), read_only=read_only)


class CompanyCheckOut(BaseModel):
    vat: str | None = None  # partita IVA scritta nell'annuncio, con la cifra di controllo giusta
    agency: str | None = None  # nome da cercare nell'Albo («» se non scritto); None = non è un'agenzia
    albo_url: str = ALBO_URL
    check: VatCheck | None = None  # ultimo esito di VIES ancora valido
    name_differs: bool = False  # solo informativo


@router.get("/profiles/{profile_id}/jobs/{job_id}/company", response_model=CompanyCheckOut)
def job_company(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> CompanyCheckOut:
    """Cosa si può controllare dell'azienda: regole locali ed esito già salvato, nessuna chiamata di rete."""
    posting, out = _company(profile_id, job_id, session, user)
    return _with_check(posting, out, cached_check(out.vat) if out.vat else None)


@router.post("/profiles/{profile_id}/jobs/{job_id}/company", response_model=CompanyCheckOut)
def check_company(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> CompanyCheckOut:
    """«Controlla la partita IVA»: a VIES va solo il numero trovato nell'annuncio, mai uno scritto dal client."""
    posting, out = _company(profile_id, job_id, session, user)
    if not out.vat:
        raise HTTPException(422, "Nell'annuncio non c'è una partita IVA da controllare")
    session.close()  # la chiamata a VIES può durare: non si tiene aperta la transazione
    return _with_check(posting, out, check_vat(out.vat))


def _with_check(posting: JobPosting, out: CompanyCheckOut, check: VatCheck | None) -> CompanyCheckOut:
    # il nome si confronta solo con un'azienda iscritta, e non per le agenzie (il datore è un altro)
    differs = bool(check and out.agency is None and name_differs(posting.company, check.name))
    return out.model_copy(update={"check": check, "name_differs": differs})


def _company(profile_id: uuid.UUID, job_id: uuid.UUID, session: Session,
             user: CurrentUser) -> tuple[JobPosting, CompanyCheckOut]:
    profile = get_owned_profile(session, user, profile_id)
    job = session.get(Job, job_id)
    if job is None or job.profile_id != profile.id:
        raise HTTPException(404, "Annuncio non trovato")
    posting = JobPosting.model_validate(job.data or {})
    # il testo intero (`raw_text`) serve: la partita IVA sta spesso in fondo, oltre la descrizione salvata
    text = f"{posting.title or ''} {posting.description or ''} {job.raw_text or ''}"
    return posting, CompanyCheckOut(vat=find_vat(text), agency=agency_name(posting))


@router.get("/profiles/{profile_id}/jobs/export", response_class=Response,
            responses={200: {"content": {"text/csv": {}, XLSX: {}}}})
def export_jobs_file(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                     fmt: Literal["xlsx", "csv"] = "xlsx") -> Response:
    """Annunci proposti (non scartati) con contatti, link LinkedIn e punteggio."""
    profile = get_owned_profile(session, user, profile_id)
    rows = []
    for job in session.exec(select(Job).where(Job.profile_id == profile.id, is_listing())).all():
        match = session.get(JobMatch, job.id)  # le spontanee non sono annunci (come nell'elenco)
        if match is not None and match.status == "scartato":
            continue
        contacts = list(session.exec(select(JobContact).where(JobContact.job_id == job.id)).all())
        rows.append((job, match, contacts))
    rows.sort(key=lambda r: -(r[1].score if r[1] else -1))
    media = "text/csv; charset=utf-8" if fmt == "csv" else XLSX
    return Response(export_jobs(rows, fmt, _attachment_names(session, profile.id, [r[0] for r in rows])),
                    media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="annunci.{fmt}"'})


def _attachment_names(session: Session, profile_id: uuid.UUID, jobs: list[Job]) -> dict[uuid.UUID, list[str]]:
    """Nomi dei file salvati nei documenti per ogni annuncio (colonna «Allegati», spec js-formati §6): quelli legati
    all'annuncio e quelli già in archivio indicati dalla sua lista di allegati. Mai i documenti riservati."""
    rows = session.exec(select(Document.id, Document.job_id, Document.original_name).where(
        Document.profile_id == profile_id,
        or_(col(Document.category).is_(None), col(Document.category).not_in(RESERVED)))).all()
    docs = {doc_id: (job_id, name) for doc_id, job_id, name in rows}
    names: dict[uuid.UUID, list[str]] = {}
    for job_id, name in docs.values():
        if job_id is not None:
            names.setdefault(job_id, []).append(name)
    for job in jobs:
        found = (job.data or {}).get("attachments")
        for item in found if isinstance(found, list) else []:
            try:
                doc = docs.get(uuid.UUID(str(item.get("document_id"))))
            except (ValueError, AttributeError):  # allegato senza documento o scritto male: si salta
                continue
            if doc is not None and doc[0] != job.id:
                names.setdefault(job.id, []).append(doc[1])
    return names


@router.post("/jobs/{job_id}/status", response_model=JobMatch)
def set_job_status(job_id: uuid.UUID, body: JobStatusIn, session: SessionDep, user: CurrentUser) -> JobMatch:
    match = session.get(JobMatch, job_id)
    if match is None:
        raise HTTPException(404, "Annuncio non trovato")
    get_owned_profile(session, user, match.profile_id)
    if body.status == "scartato":
        return learning.record_discard(session, match, body.reason or "altro", body.note)
    if match.status == "scartato":
        learning.revert_discard(session, match)
    newly_saved = body.status == "salvato" and match.status != "salvato"
    previous = match.status
    if newly_saved:
        match.saved_at = datetime.now(UTC)
    match.status, match.discard_reason, match.discard_note, match.discarded_at = body.status, None, None, None
    session.add(match)
    session.commit()
    session.refresh(match)
    if newly_saved:  # «Le mie azioni» (F17): il salvataggio si può annullare dal pannello
        job = session.get(Job, match.job_id)
        title = str((job.data or {}).get("title") or "").strip() if job else ""
        record_action(session, match.profile_id, "annuncio_salvato",
                      f"Annuncio salvato: {title}" if title else "Annuncio salvato",
                      {"job_id": str(match.job_id), "previous_status": previous})
        session.refresh(match)  # il commit del registro fa scadere l'oggetto: la risposta lo rilegge
    return match


@router.post("/profiles/{profile_id}/search", response_model=tasks.Task)
def start_search(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> tasks.Task:
    """Avvia la ricerca; se ce n'è già una in coda o in corso restituisce quella."""
    profile = get_owned_profile(session, user, profile_id)
    return search.submit_search(session, profile.id)


@router.get("/profiles/{profile_id}/search/last", response_model=SearchRun | None)
def last_search(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> SearchRun | None:
    profile = get_owned_profile(session, user, profile_id)
    return search.last_run(session, profile.id)


@router.get("/profiles/{profile_id}/suggestions", response_model=list[learning.Suggestion])
def get_suggestions(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[learning.Suggestion]:
    """Suggerimenti sulle preferenze nati dagli scarti: si applicano solo se l'utente li accetta."""
    return learning.preference_suggestions(get_owned_profile(session, user, profile_id))


@router.get("/profiles/{profile_id}/gaps", response_model=list[learning.Gap])
def get_gaps(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[learning.Gap]:
    return learning.recurring_gaps(session, get_owned_profile(session, user, profile_id))
