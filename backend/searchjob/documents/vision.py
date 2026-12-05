"""Lettura delle foto con il Lettore di foto quando l'OCR legge male (spec Fase 11 §A.5, Provider AI liberi §3).

Il provider è quello scelto per il ruolo (finché la scelta manca, solo i modelli sul PC: lo fa il runner); dove
può andare l'immagine lo decide `privacy.destination.route` dal tipo di dato che il chiamante dichiara.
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
from searchjob.privacy import Consent, Data

ROLE = "lettore_foto"
MIN_CONFIDENCE = 60.0  # sotto questa confidenza media l'OCR è incerto
MAX_SIDE = 1600
MAX_SCAN_PAGES = 3  # pagine scansionate di un annuncio in PDF rilette dall'AI locale

log = logging.getLogger(__name__)


def needs_help(confidence: float | None) -> bool:
    return confidence is None or confidence < MIN_CONFIDENCE


# Foto dei documenti dell'utente: finché `ingest` non riconosce l'identità prima di ogni invio (tappa P4) vale
# «nel dubbio è identità» (spec §5.3): al cloud mai senza conferma, sul PC come prima.
DOCUMENT_PHOTO = Data.IDENTITY_IMAGE


def available(session: Session, profile_id: Any, data: Data = DOCUMENT_PHOTO) -> bool:
    """C'è un modello con la visione a cui la politica manda questa immagine senza conferme? Nessuna chiamata."""
    from searchjob.ai.runner import vision_ready

    return vision_ready(session, ROLE, profile_id, data)


def as_jpeg(data: bytes) -> bytes:
    """Prima pagina come JPEG ridotto (lato lungo al massimo 1600 px): meno memoria per il modello locale."""
    image = ImageOps.exif_transpose(open_image(data)).convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


def read_image(session: Session, profile_id: uuid.UUID, image: bytes, ocr_text: str = "", label: str = "", *,
               data: Data, consents: tuple[Consent, ...] = (), document_id: uuid.UUID | None = None,
               remembered_image: bool = False) -> str | None:
    """Il testo letto dal Lettore di foto con il provider scelto, o None se nessun modello legge. `data` dice che
    cosa è l'immagine (locandina = pubblica, foto di un documento = personale o d'identità): dove può andare lo
    decide la politica nel runner. `ConsentRequired` non si cattura: la gestisce chi ha il documento."""
    from searchjob.ai.runner import AllModelsFailed, ConsentRequired, run_role

    try:
        result = run_role(ROLE, {"testo_ocr": ocr_text[:4000]}, profile_id=profile_id, session=session,
                          images=[as_jpeg(image)], data=data, consents=consents, document_id=document_id,
                          remembered_image=remembered_image)
    except ConsentRequired:
        raise
    except AllModelsFailed as exc:
        log.info("Immagine %s non letta dall'AI: %s", label, exc)
        return None
    except Exception:  # noqa: BLE001 - risposta non valida o modello fermo: resta il testo dell'OCR
        log.exception("Lettura con l'AI non riuscita per %s", label)
        return None
    text = str(result.get("testo") or "").strip()
    return text or None


def read_locally(session: Session, doc: Document, data: bytes, ocr_text: str = "") -> str | None:
    """Foto di un documento dell'utente (`ingest`): «nel dubbio è identità» finché P4 non riconosce l'identità
    prima; senza conferma resta il testo dell'OCR, come quando non c'è un modello sul PC."""
    from searchjob.ai.runner import ConsentRequired

    try:
        return read_image(session, doc.profile_id, data, ocr_text, label=str(doc.id), data=DOCUMENT_PHOTO,
                          document_id=doc.id)
    except ConsentRequired:
        return None


def scan_reader(session: Session, profile_id: uuid.UUID) -> ScanReader | None:
    """Lettore delle locandine e delle pagine scansionate degli annunci (immagini pubbliche: anche al cloud, senza
    conferma), solo se un modello con la visione le può leggere."""
    if not available(session, profile_id, Data.PUBLIC_IMAGE):
        return None
    return lambda image, ocr_text: read_image(session, profile_id, image, ocr_text, label="annuncio",
                                              data=Data.PUBLIC_IMAGE)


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
