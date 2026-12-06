"""Lettura delle foto con il Lettore di foto quando l'OCR legge male (spec Fase 11 §A.5, Provider AI liberi §3).

Il provider è quello scelto per il ruolo (finché la scelta manca, solo i modelli sul PC: lo fa il runner); dove
può andare l'immagine lo decide `privacy.destination.route` dal tipo di dato che il chiamante dichiara.
"""

import io
import logging
import uuid
from dataclasses import dataclass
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


def available(session: Session, profile_id: Any, data: Data) -> bool:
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
               remembered_image: bool = False, used: dict[str, Any] | None = None) -> str | None:
    """Il testo letto dal Lettore di foto con il provider scelto, o None se nessun modello legge. `data` dice che
    cosa è l'immagine (locandina = pubblica, foto di un documento = personale o d'identità): dove può andare lo
    decide la politica nel runner. `ConsentRequired` non si cattura: la gestisce chi ha il documento. `used`: chi
    ha letto (vedi `run_role`)."""
    from searchjob.ai.runner import AllModelsFailed, ConsentRequired, run_role

    try:
        result = run_role(ROLE, {"testo_ocr": ocr_text[:4000]}, profile_id=profile_id, session=session,
                          images=[as_jpeg(image)], data=data, consents=consents, document_id=document_id,
                          remembered_image=remembered_image, used=used)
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


@dataclass(frozen=True)
class Reading:
    text: str
    method: str  # ai_locale | ai_testo (al cloud solo il testo dell'OCR) | ai_immagine (al cloud l'immagine)


def read_document(session: Session, doc: Document, image: bytes, ocr_text: str = "", *, data: Data,
                  consents: tuple[Consent, ...] = ()) -> Reading | None:
    """Foto o pagina scansionata di un documento dell'utente (`ingest`). `data` lo decide chi ha riconosciuto il
    documento sul PC (personale, d'identità o nel dubbio = d'identità); «sempre per questo documento» vale da
    `doc.cloud_image_ok` (mai per l'identità: lo esclude la politica). `ConsentRequired` passa al chiamante."""
    used: dict[str, Any] = {}
    text = read_image(session, doc.profile_id, image, ocr_text, label=str(doc.id), data=data, consents=consents,
                      document_id=doc.id, remembered_image=doc.cloud_image_ok, used=used)
    if not text:
        return None
    return Reading(text, "ai_locale" if used.get("local") else "ai_immagine" if used.get("image") else "ai_testo")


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


def private_reader(session: Session, profile_id: uuid.UUID, *, cloud_ok: bool = False) -> ScanReader | None:
    """Lettore per una foto caricata dall'utente (può mostrare altro oltre al testo): di norma solo un modello sul PC
    (None se non c'è). Con `cloud_ok` (conferma esplicita, valida per questa lettura soltanto) anche il cloud, come
    per i documenti d'identità: due conferme su un documento nuovo. Errore R8-7."""
    if cloud_ok:
        doc = uuid.uuid4()
        consents = (Consent("identita", doc), Consent("immagine", doc))
        return lambda image, ocr_text: read_image(session, profile_id, image, ocr_text, label="foto", data=Data.IDENTITY_IMAGE,
                                                  consents=consents, document_id=doc)
    if not available(session, profile_id, Data.IDENTITY_IMAGE):
        return None
    return lambda image, ocr_text: read_image(session, profile_id, image, ocr_text, label="foto",
                                              data=Data.IDENTITY_IMAGE)


def cloud_reading_possible(session: Session, profile_id: uuid.UUID) -> bool:
    """Sul PC nessuno legge la foto ma un modello cloud con la visione sì, dopo la conferma dell'utente."""
    return available(session, profile_id, Data.PUBLIC_IMAGE) and not available(session, profile_id, Data.IDENTITY_IMAGE)
