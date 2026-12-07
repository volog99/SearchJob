"""Documenti dell'utente: interfaccia pubblica per gli altri moduli (import leggeri, i lettori si caricano solo se servono)."""

import uuid
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sqlmodel import Session

    from searchjob.documents.models import Document

ScanReader = Callable[[bytes, str], str | None]  # (immagine, testo dell'OCR) → testo letto dall'AI sul PC, o None


def document_text(data: bytes, content_type: str, url: str, read_scan: ScanReader | None = None) -> str | None:
    """Testo di un annuncio scaricato in PDF, Word, Excel o immagine; None per pagine web e testo (vedi `fetched`)."""
    from searchjob.documents.fetched import document_text as read

    return read(data, content_type, url, read_scan)


def scan_reader(session: Session, profile_id: uuid.UUID) -> ScanReader | None:
    """Lettore con l'AI sul PC (mai il cloud) per locandine e scansioni, None se non c'è un modello con la visione."""
    from searchjob.documents.vision import scan_reader as reader

    return reader(session, profile_id)


def private_reader(session: Session, profile_id: uuid.UUID, *, cloud_ok: bool = False) -> ScanReader | None:
    """Lettore per la foto di un utente: sul PC; il cloud solo con `cloud_ok` (conferma esplicita, ogni volta)."""
    from searchjob.documents.vision import private_reader as reader

    return reader(session, profile_id, cloud_ok=cloud_ok)


def cloud_reading_possible(session: Session, profile_id: uuid.UUID) -> bool:
    """Un modello cloud con la visione potrebbe leggere la foto, dopo la conferma dell'utente."""
    from searchjob.documents.vision import cloud_reading_possible as possible

    return possible(session, profile_id)


def reserved_kind(doc: Document) -> str | None:
    """«identita» se riconosciuto d'identità sul PC, «dubbio» se nel dubbio o in attesa di conferma, altrimenti None:
    finché non è archiviato, il nome del file di un documento così non si mostra a un'AI in cloud."""
    from searchjob.documents import consent

    if kind := consent.sensitivity(doc):
        return kind[0]
    return "dubbio" if doc.status == consent.PENDING else None


def is_large_image(data: bytes, min_side: int) -> bool:
    from searchjob.documents.fetched import is_large_image as check

    return check(data, min_side)


def is_edc(data: dict[str, Any]) -> bool:
    """Vero se il JSON è una credenziale digitale europea (Europass EDC), che si conserva nei Documenti."""
    # import qui dentro: i lettori tirano dentro anche l'OCR, chi importa `searchjob.documents` non li paga
    from searchjob.documents.readers.credentials import is_edc as check

    return check(data)


# Documenti d'identità o nel dubbio che aspettano la conferma dell'utente (spec Provider AI liberi §5.3)
CONSENT_PENDING = "da_confermare"
CONSENT_PHASE = "da confermare"
IDENTITY_LABEL = "Documento d'identità"


def sensitivity(doc: Any) -> tuple[str, str | None] | None:
    """(«identita», tipo) o («dubbio», None) se al cloud va solo con conferma; None per gli altri documenti."""
    from searchjob.documents.consent import sensitivity as check

    return check(doc)


def identity_type(doc: Any) -> str | None:
    """Il tipo se è un documento d'identità (parole, MRZ o categoria scelta), altrimenti None."""
    from searchjob.documents.consent import identity_type as check

    return check(doc)


def classify_text(text: str) -> Any:
    """Tipo e categoria riconosciuti dal testo sul PC, o None."""
    from searchjob.documents.classify import classify

    return classify(text)


def ask_consent(doc: Any, kind: str, provider: str) -> None:
    """Il documento si ferma in «da confermare» con la domanda salvata (la rotta risponde senza rifare l'OCR)."""
    from searchjob.documents.consent import ask

    ask(doc, kind, provider)


__all__ = ["CONSENT_PENDING", "CONSENT_PHASE", "IDENTITY_LABEL", "ScanReader", "ask_consent", "classify_text",
           "cloud_reading_possible", "document_text", "identity_type", "is_edc", "is_large_image", "private_reader",
           "scan_reader", "sensitivity"]
