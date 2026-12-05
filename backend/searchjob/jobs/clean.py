"""Punto unico che ripulisce il testo esterno (annunci, pagine, recensioni) prima di mandarlo all'AI.

Toglie testo nascosto e caratteri invisibili (`sanitize_external`) e i dati di terzi (email, telefoni, referenti).
Chi chiama `run_role` con il testo di un annuncio passa sempre da qui.
"""

from typing import Any

from searchjob.jobs.contacts import strip_contacts
from searchjob.jobs.models import JobPosting
from searchjob.privacy import sanitize_external

_TEXT_FIELDS = ("title", "company", "location", "comune", "contract", "schedule", "salary_unit", "description")
_THIRD_PARTY = {"apply_email"}  # contatto dell'azienda: serve per inviare, non all'AI
_NOT_FOR_AI = _THIRD_PARTY | {"read_with"}  # «Letto con»: serve all'esportazione, non al ragionamento


def clean_text(text: str | None) -> tuple[str, list[str]]:
    """Testo libero ripulito e i segnali trovati (da aggiungere a `scam_flags` quando si valuta un annuncio)."""
    if not text:
        return "", []
    cleaned, flags = sanitize_external(text)
    return strip_contacts(cleaned), flags


def clean_posting(posting: JobPosting) -> tuple[JobPosting, list[str]]:
    """Annuncio con tutti i campi di testo ripuliti, più i segnali trovati (senza ripetizioni)."""
    flags: list[str] = []
    data = posting.model_dump()
    for key in _TEXT_FIELDS:
        if data.get(key):
            data[key], found = sanitize_external(data[key])
            flags += found
    data["description"] = strip_contacts(data.get("description") or "") or None  # dati di terzi: mai all'AI
    cleaned = []
    for item in data.get("requirements") or []:
        text, found = clean_text(item)
        cleaned.append(text)
        flags += found
    data["requirements"] = cleaned
    return JobPosting(**data), list(dict.fromkeys(flags))


def posting_for_ai(posting: JobPosting | dict[str, Any] | None, *, max_description: int | None = None) -> dict[str, Any]:
    """Annuncio pronto per il payload di un ruolo AI: ripulito, senza campi vuoti e senza contatti dell'azienda."""
    if not posting:
        return {}
    source = posting if isinstance(posting, JobPosting) else JobPosting(**posting)
    data = clean_posting(source)[0].model_dump(exclude_none=True, exclude=_NOT_FOR_AI)
    if max_description and data.get("description"):
        data["description"] = data["description"][:max_description]
    return data
