"""Documenti dell'utente: interfaccia pubblica per gli altri moduli (import leggeri, i lettori si caricano solo se servono)."""

import uuid
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sqlmodel import Session

ScanReader = Callable[[bytes, str], str | None]  # (immagine, testo dell'OCR) → testo letto dall'AI sul PC, o None


def document_text(data: bytes, content_type: str, url: str, read_scan: ScanReader | None = None) -> str | None:
    """Testo di un annuncio scaricato in PDF, Word, Excel o immagine; None per pagine web e testo (vedi `fetched`)."""
    from searchjob.documents.fetched import document_text as read

    return read(data, content_type, url, read_scan)


def scan_reader(session: Session, profile_id: uuid.UUID) -> ScanReader | None:
    """Lettore con l'AI sul PC (mai il cloud) per locandine e scansioni, None se non c'è un modello con la visione."""
    from searchjob.documents.vision import scan_reader as reader

    return reader(session, profile_id)


def is_large_image(data: bytes, min_side: int) -> bool:
    from searchjob.documents.fetched import is_large_image as check

    return check(data, min_side)


def is_edc(data: dict[str, Any]) -> bool:
    """Vero se il JSON è una credenziale digitale europea (Europass EDC), che si conserva nei Documenti."""
    # import qui dentro: i lettori tirano dentro anche l'OCR, chi importa `searchjob.documents` non li paga
    from searchjob.documents.readers.credentials import is_edc as check

    return check(data)


__all__ = ["ScanReader", "document_text", "is_edc", "is_large_image", "scan_reader"]
