"""Interfaccia pubblica del CV su misura: un solo percorso per la candidatura veloce e il server MCP."""

import uuid
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session

from searchjob.cv.models import GeneratedCV
from searchjob.cv.privacy_clause import needs_clause
from searchjob.cv.render import generate_cv
from searchjob.cv.tailor import Tailored, tailor_cv
from searchjob.cv.translate import is_english, translate_sheet
from searchjob.settings.service import get_settings


@dataclass
class TailoredCv:
    tailored: Tailored  # scheda adattata (anche per firma e oggetto dell'email) e rapporto sulle parole chiave
    cv: GeneratedCV  # PDF salvato nei documenti


def tailored_cv(session: Session, profile: Any, ad_text: str, *, job_id: uuid.UUID,
                variante: str | None = None) -> TailoredCv:
    """CV su misura per un annuncio, salvato in PDF: in inglese se l'annuncio è in inglese.

    Solleva `FidelityError` se il CV adattato o la traduzione aggiungono fatti non presenti nella scheda."""
    tailored = tailor_cv(session, profile, ad_text, variante=variante)
    lang = "en" if is_english(ad_text) else "it"
    sheet = translate_sheet(session, profile, tailored.sheet) if lang == "en" else tailored.sheet
    cv = generate_cv(session, profile, "moderno", lang, sheet=sheet, job_id=job_id, report=tailored.report,
                     privacy=needs_clause(ad_text, get_settings(session).privacy_clause))
    return TailoredCv(tailored, cv)
