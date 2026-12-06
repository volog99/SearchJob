"""Foto di un annuncio (spec ridisegno §3.6, F28): letta sul PC (OCR e, se c'è, l'AI locale con la visione), poi il
testo entra in `import_manual` come un annuncio incollato. La foto la carica l'utente e può mostrare altro: di norma
non lascia il PC; solo con una conferma esplicita, chiesta ogni volta, la legge un modello cloud con la visione."""

from typing import Any

from sqlmodel import Session

from searchjob.documents import (
    cloud_reading_possible,
    document_text,
    is_large_image,
    private_reader,
)

MAX_PHOTO_BYTES = 10 * 1024 * 1024
NOT_A_PHOTO = "Questa non è una foto: carica un'immagine JPG o PNG dell'annuncio"
NEEDS_CONFIRMATION = ("Sul PC la foto non si legge. Serve la tua conferma per mandarla a un modello AI in cloud: "
                      "la foto parte solo se confermi, ogni volta")
UNREADABLE = "Non riesco a leggere la foto: incolla il testo dell'annuncio"


def is_photo(data: bytes) -> bool:
    """Immagine vera (dai primi byte, mai dal nome o dal tipo dichiarato)."""
    try:
        return is_large_image(data, 1)
    except Exception:  # noqa: BLE001 - un'immagine rovinata non è una foto leggibile
        return False


def cloud_possible(session: Session, profile: Any) -> bool:
    return cloud_reading_possible(session, profile.id)


def photo_text(session: Session, profile: Any, data: bytes, *, cloud_ok: bool = False) -> str:
    """Testo letto dalla foto (vuoto se non si legge nulla). Senza `cloud_ok` l'immagine resta sul PC."""
    reader = private_reader(session, profile.id, cloud_ok=cloud_ok)
    return (document_text(data, "image/*", "foto-annuncio", reader) or "").strip()
