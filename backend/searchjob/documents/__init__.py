"""Documenti dell'utente: interfaccia pubblica per gli altri moduli (import leggeri, i lettori si caricano solo se servono)."""

from typing import Any


def is_edc(data: dict[str, Any]) -> bool:
    """Vero se il JSON è una credenziale digitale europea (Europass EDC), che si conserva nei Documenti."""
    # import qui dentro: i lettori tirano dentro anche l'OCR, chi importa `searchjob.documents` non li paga
    from searchjob.documents.readers.credentials import is_edc as check

    return check(data)


__all__ = ["is_edc"]
