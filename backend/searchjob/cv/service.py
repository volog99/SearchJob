"""Interfaccia pubblica del CV su misura: un solo percorso per la candidatura veloce e il server MCP.

Due passi: `draft_cv` adatta (e traduce) la scheda senza salvare nulla, `save_cv` crea il PDF. Chi prepara anche
altro (la lettera) salva il CV per ultimo, così un errore a metà non lascia PDF orfani."""

import uuid
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session

from searchjob.cv.models import GeneratedCV
from searchjob.cv.privacy_clause import needs_clause
from searchjob.cv.render import Style, generate_cv
from searchjob.cv.tailor import Tailored, tailor_cv
from searchjob.cv.translate import is_english, translate_sheet
from searchjob.profiles import Sheet
from searchjob.settings.service import get_settings


@dataclass
class CvDraft:
    tailored: Tailored  # scheda adattata (anche per firma e oggetto dell'email) e rapporto sulle parole chiave
    sheet: Sheet  # la scheda da stampare: tradotta se l'annuncio è in inglese
    lang: str
    privacy: bool  # clausola privacy in fondo al CV
    style: Style = "moderno"  # «stampa» (due colonne) solo con l'esperimento «cv_colonne»


@dataclass
class TailoredCv:
    tailored: Tailored
    cv: GeneratedCV  # PDF salvato nei documenti


def draft_cv(session: Session, profile: Any, ad_text: str, *, variante: str | None = None,
             colonne: str | None = None) -> CvDraft:
    """Scheda adattata all'annuncio, in inglese se l'annuncio è in inglese; non salva nulla.

    Solleva `FidelityError` se l'adattamento o la traduzione aggiungono fatti non presenti nella scheda."""
    tailored = tailor_cv(session, profile, ad_text, variante=variante)
    lang = "en" if is_english(ad_text) else "it"
    sheet = translate_sheet(session, profile, tailored.sheet) if lang == "en" else tailored.sheet
    return CvDraft(tailored, sheet, lang, needs_clause(ad_text, get_settings(session).privacy_clause),
                   style_for(colonne))


def style_for(colonne: str | None) -> Style:
    """Modello del CV per la variante «una o due colonne» (spec dell'invio §7)."""
    return "stampa" if colonne == "due" else "moderno"


def save_cv(session: Session, profile: Any, draft: CvDraft, *, job_id: uuid.UUID) -> GeneratedCV:
    """Il PDF del CV adattato, salvato nei documenti del profilo."""
    return generate_cv(session, profile, draft.style, draft.lang, sheet=draft.sheet, job_id=job_id,
                       report=draft.tailored.report, privacy=draft.privacy)


def tailored_cv(session: Session, profile: Any, ad_text: str, *, job_id: uuid.UUID,
                variante: str | None = None) -> TailoredCv:
    """CV su misura per un annuncio, salvato in PDF (i due passi insieme)."""
    draft = draft_cv(session, profile, ad_text, variante=variante)
    return TailoredCv(draft.tailored, save_cv(session, profile, draft, job_id=job_id))
