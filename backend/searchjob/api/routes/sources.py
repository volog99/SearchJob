import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlmodel import Session, select

from searchjob.api.deps import CurrentUser, SessionDep, get_current_user
from searchjob.core import audit, tasks
from searchjob.jobs import discovery, find_sources, rawdata, site_session
from searchjob.jobs.models import (
    EXCEPTION,
    EXCEPTION_KINDS,
    EXCEPTION_VERSION,
    OFF_FROM,
    ROBOTS,
    STREAK,
    Source,
)
from searchjob.jobs.sources import (
    KEY_SOURCES,
    discards,
    missing_key,
    validate_source_config,
)
from searchjob.jobs.sources.ats import companies as ats_companies
from searchjob.jobs.sources.base import SourceKind
from searchjob.jobs.sources.recipe_page import AI_READING
from searchjob.models import Message
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["sources"])


class SourceIn(BaseModel):
    kind: SourceKind
    name: str = ""
    config: dict[str, Any] = {}


class SourceStatusIn(BaseModel):
    """Interruttore della fonte e, solo per i siti letti con una ricetta, «Leggi con l'AI invece della ricetta»."""
    status: Literal["attiva", "disattiva"] | None = None
    ai_reading: bool | None = None
    accept_exception: bool | None = None  # solo per i siti che vietano la lettura automatica (Indeed)


def _owned_source(session: Session, user: Any, source_id: uuid.UUID) -> Source:
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "Fonte non trovata")
    get_owned_profile(session, user, source.profile_id)
    return source


class DiscardsOut(BaseModel):
    """Annunci letti e scartati negli ultimi 7 giorni, con il motivo (solo fonti da remoto)."""
    read: int
    fit: int
    role: int
    zone: int
    language: int
    timezone: int
    categories: list[str]


class ExceptionOut(BaseModel):
    accepted_at: str
    text_version: int


class RobotsOut(BaseModel):
    """Esito di robots.txt all'ultima lettura: solo informazione, la lettura non si ferma."""
    host: str
    allowed: bool
    crawl_delay: float | None = None


class SourceOut(BaseModel):
    """Fonte con il motivo per cui non si può accendere (`key_missing`: manca la chiave API)."""
    id: uuid.UUID
    profile_id: uuid.UUID
    kind: str
    name: str
    config: dict[str, Any]
    status: str
    last_error: str | None
    last_run_at: datetime | None
    created_at: datetime
    key_missing: str | None = None
    discards: DiscardsOut | None = None
    exception: ExceptionOut | None = None
    robots: RobotsOut | None = None
    error_streak: int = 0  # errori di fila (sola lettura: il contatore interno resta fuori da `config`)
    auto_off: bool = False  # spenta da sola dopo gli errori di fila: la riga lo dice

    @field_validator("config")
    @classmethod
    def _hide_internal(cls, config: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in config.items() if k not in (OFF_FROM, STREAK, EXCEPTION, ROBOTS, discards.KEY)}


def _out(source: Source, key_missing: str | None = None) -> SourceOut:
    accepted, counted = source.config.get(EXCEPTION), discards.summary(source.config)
    robots, off = source.config.get(ROBOTS), source.config.get(OFF_FROM)
    return SourceOut(**source.model_dump(), key_missing=key_missing,
                     error_streak=int(source.config.get(STREAK, 0) or 0),
                     auto_off=source.status == "disattiva" and isinstance(off, dict) and bool(off.get("auto")),
                     discards=DiscardsOut(**counted) if counted else None,
                     exception=ExceptionOut(**accepted) if isinstance(accepted, dict) else None,
                     robots=RobotsOut(**robots) if isinstance(robots, dict) else None)


@router.get("/profiles/{profile_id}/sources", response_model=list[SourceOut])
def list_sources(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[SourceOut]:
    # solo lettura (regole 68 e 110): le fonti predefinite nascono con il profilo e all'avvio
    profile = get_owned_profile(session, user, profile_id)
    reasons = {kind: missing_key(kind) for kind in KEY_SOURCES}
    sources = session.exec(select(Source).where(Source.profile_id == profile.id)).all()
    return [_out(s, reasons.get(s.kind)) for s in sorted(sources, key=lambda s: s.created_at)]


@router.post("/profiles/{profile_id}/sources", response_model=Source)
def add_source(profile_id: uuid.UUID, body: SourceIn, session: SessionDep, user: CurrentUser) -> Source:
    profile = get_owned_profile(session, user, profile_id)
    try:
        config = validate_source_config(body.kind, body.config)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    source = Source(profile_id=profile.id, kind=body.kind, name=body.name, config=config)
    session.add(source)
    session.commit()
    session.refresh(source)
    return source


NEEDS_FIX = {"errore", "da_aggiornare", "da_configurare", "in_attesa_chiave"}  # come `sourceLabels.ts`


def _switch(source: Source, status: str) -> None:
    if status == "disattiva" and source.status == "disattiva":
        return  # già spenta: lo stato salvato prima dello spegnimento non si perde
    config = {k: v for k, v in source.config.items() if k != OFF_FROM and not (status == "attiva" and k == STREAK)}
    before = source.config.get(OFF_FROM)
    if status == "disattiva" and source.status in NEEDS_FIX:
        config[OFF_FROM] = {"status": source.status, "last_error": source.last_error}
    source.config = config
    if status == "attiva" and isinstance(before, dict) and before.get("status") in NEEDS_FIX:
        source.status, source.last_error = before["status"], before.get("last_error")
    else:
        source.status, source.last_error = status, None


@router.patch("/sources/{source_id}", response_model=SourceOut)
def set_source_status(source_id: uuid.UUID, body: SourceStatusIn, session: SessionDep,
                      user: CurrentUser) -> SourceOut:
    source = _owned_source(session, user, source_id)
    if body.accept_exception:
        if source.kind not in EXCEPTION_KINDS:
            raise HTTPException(422, "Questo sito non ha bisogno di un'eccezione")
        accepted = {"accepted_at": datetime.now(UTC).isoformat(), "text_version": EXCEPTION_VERSION}
        source.config = {**source.config, EXCEPTION: accepted}
        audit.record(session, user.email, "eccezione_fonte", detail={"fonte": source.kind, **accepted})
    elif body.accept_exception is False and EXCEPTION in source.config:
        _switch(source, "disattiva")  # senza eccezione la fonte non si accende: si spegne
        source.config = {k: v for k, v in source.config.items() if k != EXCEPTION}
        audit.record(session, user.email, "eccezione_revocata", detail={"fonte": source.kind})
    if body.status == "attiva" and source.kind in EXCEPTION_KINDS and EXCEPTION not in source.config:
        raise HTTPException(409, "I termini del sito vietano la lettura automatica: serve la tua conferma "
                                 "(rischio di blocco delle letture)")
    if body.status == "attiva" and (reason := missing_key(source.kind)):
        raise HTTPException(409, reason)  # senza chiave l'interruttore resta spento
    if body.ai_reading is not None:
        if source.kind != "recipe_page":
            raise HTTPException(422, "La lettura con l'AI si sceglie solo per i siti letti con una ricetta")
        source.config = {**source.config, AI_READING: body.ai_reading}
        if body.ai_reading and source.status == "da_aggiornare":  # pausa per ricetta rotta: ora non serve più
            source.status, source.last_error = "attiva", None
    if body.status is not None:
        _switch(source, body.status)
    session.add(source)
    session.commit()
    session.refresh(source)
    return _out(source)


@router.delete("/sources/{source_id}", response_model=Message)
def delete_source(source_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    session.delete(_owned_source(session, user, source_id))
    session.commit()
    rawdata.delete(source_id)  # dati grezzi delle pagine rese (spec js-formati §6)
    site_session.forget(source_id)  # accesso di «Impara un sito»
    return Message(message="Fonte eliminata")


class DiscoverIn(BaseModel):
    roles: list[str] = []  # vuoto: le mansioni delle Preferenze
    zone: str | None = None


@router.post("/profiles/{profile_id}/sources/discover", response_model=tasks.Task)
def discover_sources(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                     body: DiscoverIn | None = None) -> tasks.Task:
    """«Cerca nuove fonti» in background, senza AI; quelle trovate restano «proposta» finché non le attivi."""
    profile = get_owned_profile(session, user, profile_id)
    body = body or DiscoverIn()
    return discovery.submit_discovery(session, profile.id, roles=body.roles[:5] or None, zone=body.zone or None)


class ManualSourceIn(BaseModel):
    url: str = Field(pattern=r"^https?://[^\s/$.?#].[^\s]*$", max_length=500)


@router.post("/profiles/{profile_id}/sources/manual", response_model=Source)
def add_by_hand(profile_id: uuid.UUID, body: ManualSourceIn, session: SessionDep, user: CurrentUser) -> Source:
    """«Aggiungi a mano»: incolli un sito o una pagina «lavora con noi» e SearchJob la classifica."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        return find_sources.add_by_hand(session, profile, body.url)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


class AtsCompanyOut(BaseModel):
    name: str
    vendor: str
    url: str


@router.get("/sources/ats-companies", response_model=list[AtsCompanyOut],
            dependencies=[Depends(get_current_user)])
def search_ats_companies(q: str = "") -> list[AtsCompanyOut]:
    """Proposte per «Aggiungi a mano»: l'indirizzo ATS di un'azienda cercata per nome. Non aggiunge fonti."""
    return [AtsCompanyOut(**asdict(c)) for c in ats_companies.search(q[:100])]


class RelearnIn(BaseModel):
    confirmed: bool = False


@router.post("/sources/{source_id}/relearn", response_model=Source)
def relearn(source_id: uuid.UUID, body: RelearnIn, session: SessionDep, user: CurrentUser) -> Source:
    """«Reimpara» un sito cambiato: nuova ricetta con l'AI, dopo la conferma del costo."""
    source = _owned_source(session, user, source_id)
    profile = get_owned_profile(session, user, source.profile_id)
    done = find_sources.relearn(session, profile, source, confirmed=body.confirmed)
    if done.status == "conferma_costo":
        raise HTTPException(409, f"Reimparare il sito costa circa {done.estimate} token: confermi?")
    if done.status == "non_leggibile":
        raise HTTPException(422, done.reason or "Il sito non si riesce a leggere in automatico")
    session.refresh(source)
    return source
