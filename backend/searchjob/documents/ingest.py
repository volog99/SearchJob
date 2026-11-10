"""Caricamento documenti: deduplica, salvataggio cifrato, estrazione del testo in background."""

import hashlib
import mimetypes
import re
import uuid
from typing import Any

from sqlmodel import Session, select

from searchjob.core import tasks
from searchjob.core.files import read_file, save_file
from searchjob.documents.extract import extract_text
from searchjob.documents.models import Document
from searchjob.documents.ocr import OcrUnavailable

PHASE_AFTER_EXTRACT = {"testo_estratto": ("analisi AI", 60), "da_verificare": ("da verificare", 100)}
MANUAL_MESSAGE = "Testo non leggibile automaticamente: installa Tesseract o inserisci i dati a mano"


def ingest_upload(session: Session, profile: Any, filename: str, data: bytes) -> Document:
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
                   storage_path=path, mime=mimetypes.guess_type(filename)[0])
    session.add(doc)
    session.commit()
    session.refresh(doc)
    tasks.submit("document.extract", {"document_id": str(doc.id)})
    return doc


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
            doc.text = extract_text(read_file(doc.storage_path), doc.original_name)
            doc.status, doc.status_message = "testo_estratto", None
        except OcrUnavailable:
            doc.status, doc.status_message = "da_verificare", MANUAL_MESSAGE
        except ValueError as exc:
            doc.status, doc.status_message = "errore", str(exc)
        except Exception as exc:  # PDF protetti o rovinati, DOCX corrotti, formati immagine non letti
            doc.status, doc.status_message = "errore", (
                f"File non leggibile ({type(exc).__name__}): se è protetto da password o rovinato, "
                "caricane una copia senza protezione oppure inserisci i dati a mano")
        doc.phase, doc.progress = PHASE_AFTER_EXTRACT.get(doc.status, ("errore", 100))
        session.add(doc)
        session.commit()
        if doc.status == "testo_estratto" and tasks.is_registered("document.analyze"):
            tasks.submit("document.analyze", {"document_id": str(doc.id)})
        return {"status": doc.status}


tasks.register("document.extract", run_extract, lane="interactive")
