"""Studio «Crea CV» (spec Fase 11 §D): impostazioni, modifica della scheda per sezione, anteprima e foto."""

import hashlib
import uuid
from typing import Any, Literal

from fastapi import APIRouter, Body, HTTPException, Response, UploadFile
from pydantic import BaseModel, ValidationError

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core.files import save_file
from searchjob.core.vault import VaultLocked
from searchjob.cv.enrich import (
    Answer,
    EnrichResult,
    Question,
    add_known_skill,
    ask_questions,
    write_points,
)
from searchjob.cv.render import render_html
from searchjob.cv.settings import CvSettings, load, photo_jpeg, photo_uri
from searchjob.documents.models import Document
from searchjob.profiles.contacts import effective_contacts
from searchjob.profiles.models import Profile, get_owned_profile
from searchjob.profiles.sheet import Sheet

router = APIRouter(tags=["cv"])
SECTIONS = ("basics", "work", "education", "skills", "languages", "certificates", "patenti", "attestati")
MAX_PHOTO = 15 * 1024 * 1024


@router.get("/profiles/{profile_id}/cv/settings", response_model=CvSettings)
def read_settings(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> CvSettings:
    return load(get_owned_profile(session, user, profile_id))


@router.put("/profiles/{profile_id}/cv/settings", response_model=CvSettings)
def save_settings(profile_id: uuid.UUID, body: CvSettings, session: SessionDep, user: CurrentUser) -> CvSettings:
    profile = get_owned_profile(session, user, profile_id)
    profile.cv_settings = body.model_dump(mode="json")
    session.add(profile)
    session.commit()
    return body


def _mark_manual(items: list[Any]) -> list[Any]:
    """Voci scritte nello studio: «inserito da te», salvo quelle che vengono da un documento."""
    out = []
    for item in items:
        if isinstance(item, dict):
            source = item.get("source") or {}
            if not source.get("document_id"):
                item = {**item, "source": {**source, "manual": True}}
        out.append(item)
    return out


@router.put("/profiles/{profile_id}/sheet/{section}", response_model=Profile)
def edit_section(profile_id: uuid.UUID, section: str, session: SessionDep, user: CurrentUser,
                 value: Any = Body(...)) -> Profile:
    """Sostituisce una sezione della scheda (per «basics» si cambiano solo i campi inviati)."""
    profile = get_owned_profile(session, user, profile_id)
    if section not in SECTIONS:
        raise HTTPException(404, "Sezione della scheda sconosciuta")
    current = dict(profile.sheet or {})
    if section == "basics":
        if not isinstance(value, dict):
            raise HTTPException(422, "I dati personali vanno inviati come oggetto")
        current["basics"] = {**(current.get("basics") or {}), **value}
    else:
        if not isinstance(value, list):
            raise HTTPException(422, "Questa sezione è un elenco")
        current[section] = _mark_manual(value)
    try:
        sheet = Sheet.model_validate(current)
    except ValidationError as exc:
        raise HTTPException(422, f"Dati non validi: {exc.errors()[0]['msg']}") from None
    profile.sheet = sheet.model_dump(mode="json", exclude_none=True)
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return profile


class PreviewIn(BaseModel):
    style: Literal["ats", "moderno", "europass"] = "ats"
    lang: Literal["it", "en"] = "it"
    sheet: dict[str, Any] | None = None  # bozza non ancora salvata: l'anteprima segue chi scrive
    settings: CvSettings | None = None


@router.post("/profiles/{profile_id}/cv/preview", response_class=Response)
def preview(profile_id: uuid.UUID, body: PreviewIn, session: SessionDep, user: CurrentUser) -> Response:
    profile = get_owned_profile(session, user, profile_id)
    try:
        sheet = Sheet.model_validate(body.sheet if body.sheet is not None else profile.sheet or {})
    except ValidationError as exc:
        raise HTTPException(422, f"Dati non validi: {exc.errors()[0]['msg']}") from None
    settings = body.settings or load(profile)
    if body.settings is not None and settings.photo_document_id is None:
        settings = settings.model_copy(update={"photo_document_id": load(profile).photo_document_id})
    try:
        photo = photo_uri(session, settings, body.style)
    except VaultLocked:
        photo = None
    html = render_html(sheet, effective_contacts(profile), body.style, body.lang, settings=settings, photo=photo)
    return Response(html, media_type="text/html; charset=utf-8")


@router.post("/profiles/{profile_id}/cv/photo", response_model=CvSettings)
async def upload_photo(profile_id: uuid.UUID, file: UploadFile, session: SessionDep, user: CurrentUser) -> CvSettings:
    """Foto del CV (facoltativa): salvata cifrata, usata solo dai modelli che la prevedono."""
    profile = get_owned_profile(session, user, profile_id)
    data = await file.read()
    if len(data) > MAX_PHOTO:
        raise HTTPException(413, "Foto troppo grande (max 15 MB)")
    try:
        jpeg = photo_jpeg(data)
    except ValueError as exc:
        raise HTTPException(422, f"Foto non valida: {exc}") from None
    doc_id = uuid.uuid4()
    try:
        path = save_file(f"{profile.id}/{doc_id}.jpg", jpeg, encrypted=True)
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per caricare la foto") from None
    session.add(Document(id=doc_id, profile_id=profile.id, sha256=hashlib.sha256(jpeg + doc_id.bytes).hexdigest(),
                         original_name="foto_cv.jpg", archive_name="Altro_FotoCV.jpg", storage_path=path,
                         mime="image/jpeg", category="altro", doc_type="Foto CV", status="analizzato",
                         phase="fatto", progress=100))
    settings = load(profile).model_copy(update={"photo": True, "photo_document_id": doc_id})
    profile.cv_settings = settings.model_dump(mode="json")
    session.add(profile)
    session.commit()
    return settings


@router.post("/profiles/{profile_id}/cv/enrich/questions", response_model=list[Question])
def enrich_questions(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Question]:
    """«Rafforza il CV»: al massimo 6 domande sulle esperienze vaghe (una chiamata AI, al clic)."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        return ask_questions(session, profile)
    except AllModelsFailed as exc:
        raise HTTPException(502, f"AI non disponibile: {exc}"[:300]) from None


class AnswersIn(BaseModel):
    answers: list[Answer]


@router.post("/profiles/{profile_id}/cv/enrich/points", response_model=EnrichResult)
def enrich_points(profile_id: uuid.UUID, body: AnswersIn, session: SessionDep, user: CurrentUser) -> EnrichResult:
    """Punti nuovi scritti solo con le risposte: diventano proposte da accettare."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        return write_points(session, profile, body.answers)
    except AllModelsFailed as exc:
        raise HTTPException(502, f"AI non disponibile: {exc}"[:300]) from None


class KnownSkillIn(BaseModel):
    name: str


@router.post("/profiles/{profile_id}/cv/known-skill", response_model=Profile)
def known_skill(profile_id: uuid.UUID, body: KnownSkillIn, session: SessionDep, user: CurrentUser) -> Profile:
    """«Lo so fare» su una parola mancante del controllo ATS."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        add_known_skill(session, profile, body.name)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    session.refresh(profile)
    return profile
