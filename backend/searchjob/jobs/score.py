"""Punteggio finale: 70% affinità AI + 30% ATS, più gli aggiustamenti delle preferenze; segnali di truffa."""

import re
import uuid
from typing import Any

from searchjob.jobs.ats import ats_score
from searchjob.jobs.models import JobMatch, JobPosting
from searchjob.jobs.rules import hard_exclusions, soft_adjustment
from searchjob.profiles.preferences import Preferences
from searchjob.profiles.sheet import Sheet

_SCAM_PATTERNS = [
    (r"whats\s?app|telegram", "Contatto solo via WhatsApp/Telegram"),
    (r"\b(pagare|versare|bonifico|quota d.iscrizione|corso a pagamento|anticipo)\b", "Richiesta di denaro"),
    (r"(copia|foto|scansione)[^.]{0,40}(documento|carta d.identit|passaporto|patente)", "Documenti d'identità chiesti subito"),
    (r"guadagn\w+ (fino a|oltre) \d", "Guadagni promessi irrealistici"),
]


def scam_signals(posting: JobPosting, text: str) -> list[str]:
    flags = []
    if not (posting.company or "").strip():
        flags.append("Annuncio anonimo: azienda non indicata (vietato dall'art. 9 d.lgs. 276/2003)")
    flags += [label for pattern, label in _SCAM_PATTERNS if re.search(pattern, text, re.I)]
    return flags


def score_job(profile: Any, job_id: uuid.UUID, posting: JobPosting, *, ai_fit: int, pros: list[str],
              gaps: list[str], scam_flags: list[str]) -> JobMatch:
    sheet = Sheet.model_validate(profile.sheet or {})
    prefs = Preferences.model_validate(profile.preferences or {})
    ats = ats_score(sheet, posting)
    origin = sheet.basics.location.city
    final = round(0.7 * max(0, min(100, ai_fit)) + 0.3 * ats.score) + soft_adjustment(posting, prefs, origin)
    return JobMatch(job_id=job_id, profile_id=profile.id, score=max(0, min(100, final)), ai_fit=ai_fit,
                    ats_score=ats.score, pros=pros, gaps=gaps + [f"Manca: {m}" for m in ats.missing[:5]],
                    scam_flags=scam_flags, excluded_reasons=hard_exclusions(posting, prefs, sheet))
