"""Impostazioni del CV scelte nello studio «Crea CV» (spec Fase 11 §D.1): tutte facoltative, vuote = come prima."""

import base64
import io
import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

BASE_SECTIONS = ["summary", "skills", "work", "education", "certs", "languages"]
# sezioni nuove (R6, F43): il testo sta nelle impostazioni del CV, non nella scheda del profilo
EXTRA_SECTIONS = ["projects", "volunteer", "publications", "interests", "references", "custom"]
SECTION_ORDER = [*BASE_SECTIONS, *EXTRA_SECTIONS]
MAX_EXTRA_ITEMS = 12
MAX_HIGHLIGHT = 12
PHOTO_SIDE = 400


class ExtraItem(BaseModel):
    title: str = Field(default="", max_length=120)
    text: str = Field(default="", max_length=1000)


class CvSettings(BaseModel):
    order: list[str] = Field(default_factory=lambda: list(SECTION_ORDER))
    hidden: list[str] = []
    highlight: list[str] = Field(default=[], max_length=MAX_HIGHLIGHT)  # competenze in evidenza
    photo: bool = False
    photo_document_id: uuid.UUID | None = None
    confirmed: list[str] = []  # «Lo so fare» dal controllo ATS: il coach dei colloqui aiuta a dimostrarle
    pages: Literal[1, 2] = 2  # 1 = impaginazione compatta, 2 = respiro (aspetto di prima di R6)
    extra: dict[str, list[ExtraItem]] = {}  # progetti, volontariato, pubblicazioni, interessi, referenze, libera

    @field_validator("order")
    @classmethod
    def _order(cls, value: list[str]) -> list[str]:
        known = [s for s in dict.fromkeys(value) if s in SECTION_ORDER]
        return known + [s for s in SECTION_ORDER if s not in known]

    @field_validator("hidden")
    @classmethod
    def _hidden(cls, value: list[str]) -> list[str]:
        return [s for s in dict.fromkeys(value) if s in SECTION_ORDER]

    @field_validator("extra")
    @classmethod
    def _extra(cls, value: dict[str, list[ExtraItem]]) -> dict[str, list[ExtraItem]]:
        clean = {k: [i for i in items if i.title.strip() or i.text.strip()][:MAX_EXTRA_ITEMS]
                 for k, items in value.items() if k in EXTRA_SECTIONS}
        return {k: v for k, v in clean.items() if v}

    @field_validator("highlight")
    @classmethod
    def _highlight(cls, value: list[str]) -> list[str]:
        return [s.strip() for s in dict.fromkeys(value) if s and s.strip()]


def load(profile: Any) -> CvSettings:
    return CvSettings.model_validate(getattr(profile, "cv_settings", None) or {})


def photo_jpeg(data: bytes) -> bytes:
    """Foto del CV quadrata e leggera (400 px, JPEG); solleva ValueError se non è un'immagine."""
    from PIL import ImageOps, UnidentifiedImageError

    from searchjob.documents.ocr import open_image

    try:
        image = ImageOps.exif_transpose(open_image(data)).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("la foto deve essere un'immagine (JPG, PNG, HEIC…)") from exc
    image = ImageOps.fit(image, (PHOTO_SIDE, PHOTO_SIDE))
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def photo_uri(session: Any, settings: CvSettings, style: str) -> str | None:
    """La foto per i modelli che la prevedono («ATS essenziale» mai: i filtri la scartano)."""
    if not settings.photo or not settings.photo_document_id or style == "ats":
        return None
    from searchjob.core.files import read_file
    from searchjob.documents.models import Document

    doc = session.get(Document, settings.photo_document_id)
    if doc is None:
        return None
    return "data:image/jpeg;base64," + base64.b64encode(read_file(doc.storage_path)).decode()
