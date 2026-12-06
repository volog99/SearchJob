import uuid
import zipfile
from datetime import date, datetime
from typing import Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Response, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, computed_field
from sqlmodel import select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.core import clock, tasks
from searchjob.core.files import read_file
from searchjob.core.vault import VaultLocked
from searchjob.documents import consent, layout, vision
from searchjob.documents.extract import extract_text
from searchjob.documents.identity import merge_front_back_pdf
from searchjob.documents.ingest import MANUAL_MESSAGE, cloud_only, ingest_many
from searchjob.documents.manage import (
    DocumentInUse,
    delete_document,
    linked_fields,
    linked_items,
)
from searchjob.documents.merge import images_to_pdf
from searchjob.documents.models import CATEGORIES, Document
from searchjob.documents.naming import archive_warnings
from searchjob.privacy import consent_tokens
from searchjob.profiles import quick_read
from searchjob.profiles.imports import is_linkedin_archive
from searchjob.profiles.models import Profile, get_owned_profile
from searchjob.profiles.proposals import Proposal

router = APIRouter(tags=["documents"])
MAX_UPLOAD = 25 * 1024 * 1024


class DocumentPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_name: str
    archive_name: str | None
    category: str | None
    doc_type: str | None
    side: str | None
    group_id: uuid.UUID | None
    upload_batch: uuid.UUID | None = None
    expiry: date | None
    status: str
    status_message: str | None
    ocr_confidence: float | None = None
    read_method: str | None = None
    cloud_image_ok: bool = False  # «Immagine, sempre per questo documento»
    analyzed_on: str | None = None  # dove è stato analizzato il testo: pc | cloud
    phase: str | None = None
    progress: int = 0
    created_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def needs_manual(self) -> bool:
        """Testo non leggibile: l'Archivio offre «Inserisci i dati a mano» (il frontend non confronta testi)."""
        return self.status_message == MANUAL_MESSAGE


@router.post("/profiles/{profile_id}/documents", response_model=list[DocumentPublic])
def upload_documents(profile_id: uuid.UUID, files: list[UploadFile], session: SessionDep,
                     user: CurrentUser, batch: uuid.UUID | None = None,
                     merge_images: bool = False) -> list[Document]:
    """`batch`: id del caricamento (finestra «Dati trovati»); `merge_images`: le foto diventano un solo PDF."""
    # `def`, non `async def` (SE-4): l'attesa del database e la lettura dei file stanno nel pool di thread; il
    # modulo è già stato ricevuto da FastAPI, `upload.file` si legge senza `await`
    profile = get_owned_profile(session, user, profile_id)
    items = []
    for upload in files:
        data = upload.file.read()
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, f"{upload.filename}: file troppo grande (max 25 MB)")
        items.append((upload.filename or "documento", data))
    if merge_images:
        try:
            items = [images_to_pdf(items)]
        except ValueError as exc:
            raise HTTPException(422, f"Unione delle pagine: {exc}") from None
    for filename, data in items:  # prima si controllano tutti: un rifiuto non lascia salvati i file precedenti
        if filename.lower().endswith(".zip") and is_linkedin_archive(data):  # altrimenti diventa tanti CSV illeggibili
            raise HTTPException(422, f"{filename}: è l'archivio di LinkedIn. Per portarlo nel profilo usa "
                                     "«Importa da LinkedIn o Europass» nella pagina Profilo")
    out = []
    for filename, data in items:
        try:
            out += ingest_many(session, profile, filename, data, batch=batch)
        except VaultLocked:
            raise HTTPException(409, "Sblocca la cassaforte per caricare documenti")
        except (ValueError, zipfile.BadZipFile) as exc:  # ZIP o EML rovinati o sospetti: il motivo in chiaro
            raise HTTPException(422, f"{filename}: {exc}"[:300]) from None
    return out


@router.get("/profiles/{profile_id}/documents", response_model=list[DocumentPublic])
def list_documents(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Document]:
    profile = get_owned_profile(session, user, profile_id)
    return list(session.exec(select(Document).where(Document.profile_id == profile.id)
                             .order_by(Document.created_at.desc())).all())  # type: ignore[attr-defined]


class ArchiveGroup(BaseModel):
    category: str
    documents: list[DocumentPublic]
    warnings: dict[str, list[str]]


@router.get("/profiles/{profile_id}/archive", response_model=list[ArchiveGroup])
def archive(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser, q: str | None = None) -> list[ArchiveGroup]:
    profile = get_owned_profile(session, user, profile_id)
    docs = list(session.exec(select(Document).where(Document.profile_id == profile.id)).all())
    if q:
        needle = q.lower()
        docs = [d for d in docs if needle in f"{d.archive_name or ''} {d.original_name} {d.doc_type or ''}".lower()]
    today = clock.today_rome()
    sides_by_group: dict[uuid.UUID, set[str]] = {}
    for d in docs:
        if d.group_id and d.side:
            sides_by_group.setdefault(d.group_id, set()).add(d.side)
    groups = []
    for category in CATEGORIES:
        items = [d for d in docs if (d.category or "altro") == category]
        if not items:
            continue
        warnings = {str(d.id): archive_warnings(d.category, sides=sides_by_group.get(d.group_id, set())
                                                if d.group_id else ({d.side} if d.side else set()),
                                                expiry=d.expiry, today=today) for d in items}
        groups.append(ArchiveGroup(category=category, warnings=warnings,
                                   documents=[DocumentPublic.model_validate(d) for d in items]))
    return groups


def _owned_doc(session: SessionDep, user: CurrentUser, document_id: uuid.UUID) -> Document:
    doc = session.get(Document, document_id)
    if doc is None:
        raise HTTPException(404, "Documento non trovato")
    get_owned_profile(session, user, doc.profile_id)
    return doc


def _disposition(name: str) -> str:
    """Nome file compatibile con tutti i browser, anche con caratteri come «–» o accenti."""
    ascii_name = name.encode("ascii", "replace").decode().replace("?", "_").replace('"', "")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}"


class DocumentAnalyzeIn(BaseModel):
    """Conferma data con un clic nella finestra «Leggi con l'AI» (spec Provider AI liberi §5.1)."""

    consent: list[Literal["identita", "immagine"]] = []
    remember_image: bool = False  # «Immagine, sempre per questo documento»: mai per l'identità
    # «È un documento d'identità?» per un documento nel dubbio: solo `false` cambia qualcosa (nessuna risposta = sì)
    is_identity: bool | None = None


class DocumentConsentAsk(BaseModel):
    detail: str
    ask: Literal["identita", "immagine"]
    provider: str
    in_doubt: bool = False  # nel dubbio: la finestra chiede anche «È un documento d'identità?»


@router.post("/documents/{document_id}/analyze", response_model=tasks.Task,
             responses={409: {"model": DocumentConsentAsk}})
def reanalyze(document_id: uuid.UUID, session: SessionDep, user: CurrentUser,
              body: DocumentAnalyzeIn | None = None) -> Any:
    """Rilegge e rianalizza. Nessun OCR qui: la domanda viene dallo stato salvato dal lavoro precedente (409); la
    conferma diventa un gettone monouso in memoria per (utente, documento), mai nel payload del lavoro."""
    # `def`, non `async def` (SE-4): database e gettoni nel pool di thread
    doc = _owned_doc(session, user, document_id)
    chosen = body is not None  # la scelta fatta nella finestra «Leggi con l'AI»
    body = body or DocumentAnalyzeIn()
    asked, doubt = consent.pending(doc), consent.asks_identity(doc)
    if asked and asked[0] not in body.consent:
        return JSONResponse(status_code=409, content=DocumentConsentAsk(
            detail=doc.status_message or "Serve la tua conferma", ask=asked[0], provider=asked[1],  # type: ignore[arg-type]
            in_doubt=doubt).model_dump())
    if (chosen and "immagine" not in body.consent and not doc.cloud_image_ok and consent.needs_image(doc)
            and cloud_only(session, doc.profile_id, vision.ROLE)):
        raise HTTPException(422, consent.NEEDS_IMAGE)  # «solo il testo» di un testo vuoto: niente parte
    if doubt and body.is_identity is False:  # «No» dell'utente, solo per questo documento: documento normale; la
        doc.identity_user_says_no = True  # conferma «identita» non serve più e non apre l'immagine (va chiesta a parte)
    identity = not doc.identity_user_says_no and (bool(asked and asked[0] == "identita")
                                                 or consent.sensitivity(doc) is not None)
    kinds = [k for k in body.consent if k != "identita" or identity]  # la conferma d'identità vale solo per lei
    if body.remember_image and "immagine" in kinds and not identity:
        doc.cloud_image_ok = True
    doc.status, doc.status_message, doc.phase, doc.progress = "caricato", None, "caricato", 5
    session.add(doc)
    session.commit()
    payload = {"document_id": str(doc.id)}
    if kinds:
        consent_tokens.give(user.id, doc.id, kinds)
        payload["actor_id"] = str(user.id)  # chi ha confermato (non la conferma): serve a ritrovare il gettone
    return tasks.submit("document.extract", payload)


@router.delete("/documents/{document_id}/cloud-image")
def forget_cloud_image(document_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> dict[str, bool]:
    """Toglie «Immagine, sempre per questo documento»."""
    doc = _owned_doc(session, user, document_id)
    doc.cloud_image_ok = False
    session.add(doc)
    session.commit()
    return {"ok": True}


@router.get("/documents/{document_id}/download")
def download(document_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Response:
    doc = _owned_doc(session, user, document_id)
    try:
        data = read_file(doc.storage_path)
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per scaricare")
    name = doc.archive_name or doc.original_name
    return Response(data, media_type=doc.mime or "application/octet-stream",
                    headers={"Content-Disposition": _disposition(name)})


def _read(doc: Document, action: str) -> bytes:
    try:
        return read_file(doc.storage_path)
    except VaultLocked:
        raise HTTPException(409, f"Sblocca la cassaforte per {action}")
    except FileNotFoundError:
        raise HTTPException(404, "File non trovato nell'archivio")


@router.get("/documents/{document_id}/view")
def view(document_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Response:
    """Il file per l'anteprima nella pagina: resta nel browser locale, mai all'AI."""
    doc = _owned_doc(session, user, document_id)
    data = _read(doc, "vedere il documento")
    disposition = _disposition(doc.archive_name or doc.original_name).replace("attachment", "inline", 1)
    return Response(data, media_type=doc.mime or "application/octet-stream",
                    headers={"Content-Disposition": disposition, "Cache-Control": "no-store"})


class DocumentText(BaseModel):
    text: str


@router.get("/documents/{document_id}/text", response_model=DocumentText)
def text(document_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> DocumentText:
    """Testo per l'anteprima dei formati che il browser non mostra (DOCX, TXT, MD)."""
    doc = _owned_doc(session, user, document_id)
    try:
        return DocumentText(text=extract_text(_read(doc, "vedere il documento"), doc.original_name))
    except ValueError as exc:
        raise HTTPException(415, str(exc))
    except Exception:  # noqa: BLE001 - file rovinato: l'anteprima lo dice, il resto continua
        raise HTTPException(422, "Il testo di questo file non si può mostrare: prova a scaricarlo")


class QuickReadOut(quick_read.QuickRead):
    documents: int  # documenti con un testo letto (senza i documenti d'identità)
    reading: int  # ancora in lettura


@router.get("/profiles/{profile_id}/quick-read", response_model=QuickReadOut)
def quick_read_documents(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> QuickReadOut:
    """Primo avvio (C8): nome, contatti e patenti dal testo dei documenti, senza AI. Mai da un documento d'identità."""
    get_owned_profile(session, user, profile_id)
    docs = session.exec(select(Document).where(Document.profile_id == profile_id)
                        .order_by(Document.created_at)).all()  # type: ignore[arg-type]
    usable = [d for d in docs if d.category != "identita" and not consent.sensitivity(d)]
    texts = [d.text for d in usable if d.text and d.status != "errore"]
    reading = sum(1 for d in docs if d.status == "caricato" and d.category != "identita")
    return QuickReadOut(**quick_read.read_texts(texts).model_dump(), documents=len(texts), reading=reading)


class ReadingOut(layout.ReadingPage):
    fields: list[layout.FoundField]
    unplaced: list[layout.UnplacedField]  # letti ma non su questa pagina: «da verificare»


@router.get("/documents/{document_id}/reading", response_model=ReadingOut)
def reading(document_id: uuid.UUID, session: SessionDep, user: CurrentUser, page: int = 0) -> ReadingOut:
    """Lettura animata (F36): le parole di una pagina con la posizione e i dati del profilo che ne vengono. Calcolata
    al momento sul PC, mai salvata né mandata a un'AI."""
    doc = _owned_doc(session, user, document_id)
    data = _read(doc, "vedere il documento")
    try:
        result = layout.read_page(data, doc.original_name, page)
    except layout.NoSuchPage as exc:
        raise HTTPException(404, str(exc))
    except layout.Unreadable as exc:
        raise HTTPException(422, str(exc))
    except layout.NoLayout as exc:
        raise HTTPException(415, str(exc))
    profile = session.get(Profile, doc.profile_id)
    pending = [(str(p.patch.get("path")), p.patch.get("value") or {}) for p in session.exec(
        select(Proposal).where(Proposal.document_id == doc.id, Proposal.status == "in_attesa")).all()
        if p.patch.get("op") == "add" and isinstance(p.patch.get("value"), dict)]
    wanted = linked_fields(profile.sheet if profile else None, doc.id, pending)
    fields = layout.find_fields(result.words, wanted)  # type: ignore[arg-type]
    seen = {(f.section, f.label, f.value) for f in fields}
    unplaced = [layout.UnplacedField(section=s, label=label, value=v) for s, label, v in wanted
                if (s, label, v) not in seen]
    return ReadingOut(**result.model_dump(), fields=fields, unplaced=unplaced)


@router.get("/documents/{document_id}/page-image")
def page_image(document_id: uuid.UUID, session: SessionDep, user: CurrentUser, page: int = 0) -> Response:
    """La pagina come immagine per la lettura animata: resta nel browser locale, mai all'AI."""
    doc = _owned_doc(session, user, document_id)
    data = _read(doc, "vedere il documento")
    try:
        jpg = layout.page_image(data, doc.original_name, page)
    except layout.NoSuchPage as exc:
        raise HTTPException(404, str(exc))
    except layout.Unreadable as exc:
        raise HTTPException(422, str(exc))
    except layout.NoLayout as exc:
        raise HTTPException(415, str(exc))
    return Response(jpg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


class LinkedItem(BaseModel):
    section: str
    index: int
    label: str


@router.get("/documents/{document_id}/data", response_model=list[LinkedItem])
def linked_data(document_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[dict]:
    """Le voci del profilo venute da questo documento («Dati estratti» e dialogo di eliminazione)."""
    doc = _owned_doc(session, user, document_id)
    profile = session.get(Profile, doc.profile_id)
    return linked_items(profile.sheet if profile else None, doc.id)


@router.delete("/documents/{document_id}")
def delete(document_id: uuid.UUID, session: SessionDep, user: CurrentUser, keep_data: bool = True) -> dict:
    doc = _owned_doc(session, user, document_id)
    try:
        delete_document(session, doc, keep_data=keep_data)
    except DocumentInUse as exc:
        raise HTTPException(409, str(exc))
    return {"ok": True}


class PairIn(BaseModel):
    other_id: uuid.UUID


@router.post("/documents/{document_id}/pair", response_model=list[DocumentPublic])
def pair(document_id: uuid.UUID, body: PairIn, session: SessionDep, user: CurrentUser) -> list[Document]:
    front, back = _owned_doc(session, user, document_id), _owned_doc(session, user, body.other_id)
    group = front.group_id or uuid.uuid4()
    for doc, side in ((front, "fronte"), (back, "retro")):
        doc.group_id, doc.side, doc.category = group, side, front.category or "identita"
        session.add(doc)
    session.commit()
    return [front, back]


@router.get("/documents/group/{group_id}/pdf")
def group_pdf(group_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Response:
    docs = list(session.exec(select(Document).where(Document.group_id == group_id)).all())
    if not docs:
        raise HTTPException(404, "Gruppo non trovato")
    get_owned_profile(session, user, docs[0].profile_id)
    by_side = {d.side: d for d in docs}
    if "fronte" not in by_side or "retro" not in by_side:
        raise HTTPException(409, "Servono fronte e retro")
    try:
        pdf = merge_front_back_pdf(read_file(by_side["fronte"].storage_path), read_file(by_side["retro"].storage_path))
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per scaricare")
    name = (by_side["fronte"].archive_name or "documento").rsplit(".", 1)[0] + "_fronte-retro.pdf"
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": _disposition(name)})
