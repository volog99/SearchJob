"""Studio «Crea CV» (spec Fase 11 §D): impostazioni, modifica della scheda per sezione, anteprima e foto."""

import hashlib
import uuid
from typing import Any, Literal

from fastapi import APIRouter, Body, HTTPException, Response, UploadFile
from pydantic import BaseModel, ValidationError

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.api.routes import sheet_items
from searchjob.core.files import save_file
from searchjob.core.vault import VaultLocked
from searchjob.cv.ats_pdf import PdfCheck, check_pdf
from searchjob.cv.enrich import (
    Answer,
    EnrichResult,
    Question,
    add_known_skill,
    ask_questions,
    write_points,
)
from searchjob.cv.models import GeneratedCV
from searchjob.cv.render import html_to_pdf, render_html, render_text
from searchjob.cv.settings import CvSettings, load, photo_jpeg, photo_uri
from searchjob.cv.versions import duplicate_version, owned_version
from searchjob.documents.manage import DocumentInUse, delete_document, ensure_free
from searchjob.documents.models import Document
from searchjob.profiles import Sheet, manual
from searchjob.profiles.contacts import effective_contacts
from searchjob.profiles.models import Profile, get_owned_profile

router = APIRouter(tags=["cv"])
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


@router.put("/profiles/{profile_id}/sheet/{section}", response_model=Profile)
def edit_section(profile_id: uuid.UUID, section: str, session: SessionDep, user: CurrentUser,
                 value: Any = Body(...)) -> Profile:
    """Sostituisce una sezione della scheda (per «basics» si cambiano solo i campi inviati)."""
    profile = get_owned_profile(session, user, profile_id)
    sheet_items.save(session, profile, lambda s: manual.replace_section(s, section, value))
    return profile


class PreviewIn(BaseModel):
    style: Literal["ats", "moderno", "europass", "stampa"] = "ats"
    lang: Literal["it", "en"] = "it"
    sheet: dict[str, Any] | None = None  # bozza non ancora salvata: l'anteprima segue chi scrive
    settings: CvSettings | None = None


def _draft(profile: Profile, body: PreviewIn) -> tuple[Sheet, CvSettings]:
    try:
        sheet = Sheet.model_validate(body.sheet if body.sheet is not None else profile.sheet or {})
    except ValidationError as exc:
        raise HTTPException(422, f"Dati non validi: {exc.errors()[0]['msg']}") from None
    settings = body.settings or load(profile)
    if body.settings is not None and settings.photo_document_id is None:
        settings = settings.model_copy(update={"photo_document_id": load(profile).photo_document_id})
    return sheet, settings


@router.post("/profiles/{profile_id}/cv/txt", response_class=Response)
def text_version(profile_id: uuid.UUID, body: PreviewIn, session: SessionDep, user: CurrentUser) -> Response:
    """Il CV in testo semplice (TXT), per i moduli online che non accettano file."""
    profile = get_owned_profile(session, user, profile_id)
    sheet, settings = _draft(profile, body)
    text = render_text(sheet, effective_contacts(profile), body.lang, settings=settings)
    return Response(text, media_type="text/plain; charset=utf-8")


@router.post("/profiles/{profile_id}/cv/ats-check", response_model=PdfCheck)
def ats_check(profile_id: uuid.UUID, body: PreviewIn, session: SessionDep, user: CurrentUser) -> PdfCheck:
    """«Leggibilità ATS» con un clic: impagina la bozza a una colonna e la rilegge come un filtro online.
    Non salva nulla (nessuna versione, nessun documento)."""
    profile = get_owned_profile(session, user, profile_id)
    sheet, settings = _draft(profile, body)
    contacts = effective_contacts(profile)
    style = "ats" if body.style in ("ats", "stampa") else body.style  # il modello a due colonne non va ai filtri
    pdf = html_to_pdf(render_html(sheet, contacts, style, body.lang, settings=settings))
    seen = sheet.model_copy(update={"basics": sheet.basics.model_copy(
        update={"email": contacts.email, "phone": contacts.phone})})
    return check_pdf(pdf, seen, "CV.pdf")


@router.post("/profiles/{profile_id}/cv/{cv_id}/duplicate", response_model=GeneratedCV)
def duplicate(profile_id: uuid.UUID, cv_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> GeneratedCV:
    profile = get_owned_profile(session, user, profile_id)
    cv = owned_version(session, profile, cv_id)
    if cv is None:
        raise HTTPException(404, "Versione del CV non trovata")
    try:
        return duplicate_version(session, profile, cv)
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per duplicare il CV") from None


@router.delete("/profiles/{profile_id}/cv/{cv_id}")
def remove_version(profile_id: uuid.UUID, cv_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> dict[str, bool]:
    profile = get_owned_profile(session, user, profile_id)
    cv = owned_version(session, profile, cv_id)
    if cv is None:
        raise HTTPException(404, "Versione del CV non trovata")
    try:
        cv_id, doc_ids = cv.id, (cv.pdf_document_id, cv.docx_document_id)
        for doc_id in doc_ids:  # prima si controllano tutti i file: niente versione cancellata a metà
            if doc_id:
                ensure_free(session, doc_id)
        for doc_id in doc_ids:
            doc = session.get(Document, doc_id) if doc_id else None
            if doc is not None:
                delete_document(session, doc, keep_data=True)
        left = session.get(GeneratedCV, cv_id)
        if left is not None:
            session.delete(left)
            session.commit()
    except DocumentInUse as exc:
        raise HTTPException(409, str(exc)) from None
    return {"ok": True}


@router.post("/profiles/{profile_id}/cv/preview", response_class=Response)
def preview(profile_id: uuid.UUID, body: PreviewIn, session: SessionDep, user: CurrentUser) -> Response:
    profile = get_owned_profile(session, user, profile_id)
    sheet, settings = _draft(profile, body)
    try:
        photo = photo_uri(session, settings, body.style)
    except VaultLocked:
        photo = None
    html = render_html(sheet, effective_contacts(profile), body.style, body.lang, settings=settings, photo=photo)
    return Response(html, media_type="text/html; charset=utf-8")


@router.post("/profiles/{profile_id}/cv/photo", response_model=CvSettings)
def upload_photo(profile_id: uuid.UUID, file: UploadFile, session: SessionDep, user: CurrentUser) -> CvSettings:
    """Foto del CV (facoltativa): salvata cifrata, usata solo dai modelli che la prevedono."""
    profile = get_owned_profile(session, user, profile_id)
    data = file.file.read()  # `def` (SE-4): database e cifratura nel pool di thread, non nel ciclo degli eventi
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
def enrich_questions(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                     esperienza: str | None = None, punto: str | None = None) -> list[Question]:
    """«Rafforza il CV»: al massimo 6 domande sulle esperienze vaghe (una chiamata AI, al clic).
    Con `esperienza` (e `punto`) solo su quel campo: «Rendi più concreto»."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        return ask_questions(session, profile, only=esperienza, focus=punto)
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
