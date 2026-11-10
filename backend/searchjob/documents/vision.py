"""Lettura delle foto con un modello AI sul PC, quando l'OCR legge male (spec Fase 11 §A.5).

Solo provider locali con la «visione» (es. qwen3-vl su Ollama): l'immagine non va mai al cloud.
"""

import io
import logging
from typing import Any

from PIL import ImageOps
from sqlmodel import Session

from searchjob.documents.models import Document
from searchjob.documents.ocr import open_image

ROLE = "lettore_foto"
MIN_CONFIDENCE = 60.0  # sotto questa confidenza media l'OCR è incerto
MAX_SIDE = 1600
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


def read_locally(session: Session, doc: Document, data: bytes, ocr_text: str = "") -> str | None:
    """Il testo letto dall'AI locale, o None se non c'è un modello sul PC con la visione o non legge nulla."""
    from searchjob.ai.runner import AllModelsFailed, run_role

    try:
        result = run_role(ROLE, {"testo_ocr": ocr_text[:4000]}, profile_id=doc.profile_id, session=session,
                          local_only=True, images=[as_jpeg(data)])
    except AllModelsFailed as exc:
        log.info("Foto %s non letta dall'AI locale: %s", doc.id, exc)
        return None
    except Exception:  # noqa: BLE001 - risposta non valida o modello fermo: resta il testo dell'OCR
        log.exception("Lettura con l'AI locale non riuscita per %s", doc.id)
        return None
    text = str(result.get("testo") or "").strip()
    return text or None
