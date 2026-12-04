"""Lettura delle foto con un modello AI sul PC, quando l'OCR legge male (spec Fase 11 §A.5).

Solo provider locali con la «visione» (es. qwen3-vl su Ollama): l'immagine non va mai al cloud.
"""

import io
import logging
import uuid
from typing import Any

from PIL import ImageOps
from sqlmodel import Session

from searchjob.documents import (
    ScanReader,  # (immagine, testo dell'OCR) → testo letto, o None
)
from searchjob.documents.models import Document
from searchjob.documents.ocr import open_image
from searchjob.documents.readers import pdf as readers_pdf
from searchjob.documents.readers.base import Extraction

ROLE = "lettore_foto"
MIN_CONFIDENCE = 60.0  # sotto questa confidenza media l'OCR è incerto
MAX_SIDE = 1600
MAX_SCAN_PAGES = 3  # pagine scansionate di un annuncio in PDF rilette dall'AI locale

log = logging.getLogger(__name__)


def needs_help(confidence: float | None) -> bool:
    return confidence is None or confidence < MIN_CONFIDENCE


def available(session: Session, profile_id: Any) -> bool:
    from searchjob.ai.runner import local_vision_ready

    return local_vision_ready(session, ROLE, profile_id)


def as_jpeg(data: bytes) -> bytes:
    """Prima pagina come JPEG ridotto (lato lungo al massimo 1600 px): meno memoria per il modello locale."""
    image = ImageOps.exif_transpose(open_image(data)).convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


def read_image(session: Session, profile_id: uuid.UUID, data: bytes, ocr_text: str = "",
               label: str = "") -> str | None:
    """Il testo letto dall'AI locale (`local_only`: mai il cloud), o None se non c'è un modello sul PC con la visione
    o non legge nulla."""
    from searchjob.ai.runner import AllModelsFailed, run_role
    from searchjob.privacy.destination import Data

    try:  # `data`: il dato più prudente finché il chiamante non dice che cosa legge (spec provider AI liberi, P3)
        result = run_role(ROLE, {"testo_ocr": ocr_text[:4000]}, profile_id=profile_id, session=session,
                          local_only=True, images=[as_jpeg(data)], data=Data.PERSONAL_IMAGE)
    except AllModelsFailed as exc:
        log.info("Immagine %s non letta dall'AI locale: %s", label, exc)
        return None
    except Exception:  # noqa: BLE001 - risposta non valida o modello fermo: resta il testo dell'OCR
        log.exception("Lettura con l'AI locale non riuscita per %s", label)
        return None
    text = str(result.get("testo") or "").strip()
    return text or None


def read_locally(session: Session, doc: Document, data: bytes, ocr_text: str = "") -> str | None:
    return read_image(session, doc.profile_id, data, ocr_text, label=str(doc.id))


def scan_reader(session: Session, profile_id: uuid.UUID) -> ScanReader | None:
    """Lettore delle locandine e delle pagine scansionate degli annunci, solo se c'è la visione sul PC."""
    if not available(session, profile_id):
        return None
    return lambda image, ocr_text: read_image(session, profile_id, image, ocr_text, label="annuncio")


def improve(data: bytes, extraction: Extraction, image: bool, read: ScanReader) -> str:
    """Testo di una locandina o di un PDF dopo l'AI locale: una foto letta male (o senza Tesseract) si rilegge
    intera, di un PDF le prime `MAX_SCAN_PAGES` pagine scansionate. Se l'AI non legge nulla resta l'OCR."""
    if image:
        return (read(data, extraction.text) or extraction.text) if needs_help(extraction.confidence) \
            else extraction.text
    pages, changed = list(extraction.pages), False
    for index in extraction.scanned[:MAX_SCAN_PAGES]:
        if index >= len(pages):
            continue
        try:
            picture = readers_pdf.render_page(data, index)
        except Exception:  # noqa: BLE001 - una pagina che non si disegna resta all'OCR
            continue
        text = read(picture, pages[index])
        if text:
            pages[index], changed = text, True
    return "\n\n".join(p for p in pages if p).strip() if changed else extraction.text
