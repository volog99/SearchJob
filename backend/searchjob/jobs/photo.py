"""Foto di un annuncio (spec ridisegno §3.6, F28): letta sul PC (OCR e, se c'è, l'AI locale con la visione), poi il
testo entra in `import_manual` come un annuncio incollato. Nessuna foto va a un provider cloud: la locandina è un
dato pubblico (`Data.PUBLIC_IMAGE`), ma `scan_reader` sceglie da sé dove leggerla."""

from typing import Any

from sqlmodel import Session

from searchjob.documents import document_text, scan_reader
from searchjob.documents.readers import IMAGE_EXT, filetype

MAX_PHOTO_BYTES = 10 * 1024 * 1024
NOT_A_PHOTO = "Questa non è una foto: carica un'immagine JPG o PNG dell'annuncio"
UNREADABLE = "Non riesco a leggere la foto: incolla il testo dell'annuncio"


def is_photo(data: bytes) -> bool:
    return filetype.detect(data) in IMAGE_EXT


def photo_text(session: Session, profile: Any, data: bytes) -> str:
    """Testo letto dalla foto (vuoto se non si legge nulla). Solleva `ValueError` con un messaggio in italiano."""
    return (document_text(data, "image/*", "foto-annuncio", scan_reader(session, profile.id)) or "").strip()
