"""Caricamento documenti: deduplica, salvataggio cifrato, estrazione del testo in background."""

import hashlib
import mimetypes
import re
import uuid
from typing import Any

from sqlmodel import Session, col, select

from searchjob.core import tasks
from searchjob.core.errors import friendly
from searchjob.core.files import read_file, save_file
from searchjob.core.vault import VaultLocked
from searchjob.documents import vision
from searchjob.documents.models import Document
from searchjob.documents.ocr import OcrUnavailable
from searchjob.documents.readers import IMAGE_EXT, read
from searchjob.documents.readers.containers import read_container

PHASE_AFTER_EXTRACT = {"testo_estratto": ("analisi AI", 60), "da_verificare": ("da verificare", 100)}
MANUAL_MESSAGE = "Testo non leggibile automaticamente: installa Tesseract o inserisci i dati a mano"
VAULT_WAIT = "in attesa della cassaforte"
VAULT_MESSAGE = "La cassaforte è chiusa. Sblocca la cassaforte e riprova: il documento riparte da solo"


def _wait_for_vault(session: Session, doc: Document) -> dict:
    """Niente errore: il documento resta in attesa e `resume_after_unlock` lo rimette in coda."""
    doc.status, doc.status_message = "caricato", VAULT_MESSAGE
    doc.phase, doc.progress = VAULT_WAIT, 0
    session.add(doc)
    session.commit()
    return {"waiting": "cassaforte"}


def resume_after_unlock(session: Session) -> int:
    """Alla riapertura della cassaforte riparte la lettura dei documenti rimasti in attesa (anche quelli finiti in
    errore per la cassaforte chiusa prima di questa correzione). Restituisce quanti ne ha rimessi in coda."""
    waiting = session.exec(select(Document).where(
        (Document.phase == VAULT_WAIT)
        | ((Document.status == "errore") & col(Document.status_message).contains("VaultLocked")))).all()
    for doc in waiting:
        doc.status, doc.status_message, doc.phase, doc.progress = "caricato", None, "caricato", 5
        session.add(doc)
    session.commit()
    for doc in waiting:
        tasks.submit("document.extract", {"document_id": str(doc.id)})
    return len(waiting)


def ingest_upload(session: Session, profile: Any, filename: str, data: bytes,
                  batch: uuid.UUID | None = None) -> Document:
    """`batch`: il caricamento di cui fa parte (finestra «Dati trovati»); un file già in archivio resta del suo."""
    digest = hashlib.sha256(data).hexdigest()
    existing = session.exec(select(Document).where(Document.profile_id == profile.id,
                                                   Document.sha256 == digest)).first()
    if existing:
        return existing
    doc_id = uuid.uuid4()
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    ext = ext if re.fullmatch(r"[a-z0-9]{1,8}", ext) else "bin"
    path = save_file(f"{profile.id}/{doc_id}.{ext}", data, encrypted=True)
    doc = Document(id=doc_id, profile_id=profile.id, sha256=digest, original_name=filename,
                   storage_path=path, mime=mimetypes.guess_type(filename)[0], upload_batch=batch)
    session.add(doc)
    session.commit()
    session.refresh(doc)
    tasks.submit("document.extract", {"document_id": str(doc.id)})
    return doc


MAX_DEPTH = 2  # ZIP dentro ZIP: al massimo due livelli


def ingest_many(session: Session, profile: Any, filename: str, data: bytes, depth: int = 0,
                batch: uuid.UUID | None = None) -> list[Document]:
    """Un file caricato → i suoi documenti: lo ZIP diventa un documento per file, l'EML resta e porta i suoi allegati."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ("zip", "eml"):
        return [ingest_upload(session, profile, filename, data, batch)]
    if depth >= MAX_DEPTH:
        raise ValueError(f"{filename}: archivi uno dentro l'altro troppo profondi")
    _, children = read_container(data, f".{ext}")
    docs = [ingest_upload(session, profile, filename, data, batch)] if ext == "eml" else []
    for name, content in children:
        docs += ingest_many(session, profile, name, content, depth + 1, batch)
    return docs


def _engine() -> Any:
    from searchjob.core.db import engine

    return engine


def run_extract(payload: dict) -> dict:
    with Session(_engine()) as session:
        doc = session.get(Document, uuid.UUID(payload["document_id"]))
        if doc is None:
            return {"skipped": True}
        doc.phase, doc.progress = "lettura del testo", 25
        session.add(doc)
        session.commit()
        tasks.report(25, f"Leggo il testo di {doc.original_name} (anche con l'OCR se è una scansione)")
        try:
            data = read_file(doc.storage_path)
        except VaultLocked:  # dopo un riavvio: il file è cifrato e la cassaforte non è ancora aperta
            return _wait_for_vault(session, doc)
        try:
            result = read(data, doc.original_name)
            doc.text, doc.ocr_confidence, doc.read_method = result.text, result.confidence, result.method
            doc.status, doc.status_message = "testo_estratto", None
        except OcrUnavailable:
            doc.status, doc.status_message = "da_verificare", MANUAL_MESSAGE
        except VaultLocked:  # cassaforte chiusa a metà lettura (es. un allegato cifrato)
            return _wait_for_vault(session, doc)
        except ValueError as exc:
            doc.status, doc.status_message = "errore", str(exc)
        except Exception as exc:  # PDF protetti o rovinati, DOCX corrotti, formati immagine non letti
            doc.status, doc.status_message = "errore", (
                f"File non leggibile ({friendly(exc)}). Se è protetto da password o rovinato, "
                "caricane una copia senza protezione oppure inserisci i dati a mano")
        if _is_image(doc.original_name) and doc.status != "errore" and vision.needs_help(doc.ocr_confidence):
            _read_with_local_ai(session, doc, data)
        doc.phase, doc.progress = PHASE_AFTER_EXTRACT.get(doc.status, ("errore", 100))
        session.add(doc)
        session.commit()
        if doc.status == "testo_estratto" and tasks.is_registered("document.analyze"):
            tasks.submit("document.analyze", {"document_id": str(doc.id)})
        return {"status": doc.status}


def _is_image(filename: str) -> bool:
    return "." in filename and "." + filename.rsplit(".", 1)[-1].lower() in IMAGE_EXT


def _read_with_local_ai(session: Session, doc: Document, data: bytes) -> None:
    """OCR incerto o assente: prova il modello AI sul PC con la visione (mai il cloud)."""
    doc.phase, doc.progress = "lettura con l'AI locale", 40
    session.add(doc)
    session.commit()  # prima del report (regola 148)
    tasks.report(40, f"La foto {doc.original_name} si legge male: la legge l'AI sul PC")
    text = vision.read_locally(session, doc, data, doc.text or "")
    if text:
        doc.text, doc.read_method = text, "ai_locale"
        doc.status, doc.status_message = "testo_estratto", None


tasks.register("document.extract", run_extract, lane="interactive")
