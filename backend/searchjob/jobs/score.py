"""Punteggio finale: 70% affinità AI + 30% ATS, più gli aggiustamenti delle preferenze; segnali di truffa."""

import re
import uuid
from typing import Any

from sqlmodel import Session

from searchjob.ai.runner import run_role
from searchjob.jobs.ats import ats_score
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.jobs.rules import hard_exclusions, soft_adjustment
from searchjob.privacy.sanitize import sanitize_external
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


BATCH_SIZE = 10
SCORE_THRESHOLD = 70  # sopra soglia: analisi approfondita e notifica (spec §7)
_BRIEF_FIELDS = ("title", "company", "location", "comune", "contract", "schedule", "salary_min", "salary_max",
                 "salary_unit", "requirements")


def _context(profile: Any) -> dict[str, Any]:
    sheet = Sheet.model_validate(profile.sheet or {})
    prefs = Preferences.model_validate(profile.preferences or {})
    return {"profilo": sheet.model_dump(mode="json", exclude_none=True),
            "preferenze": prefs.model_dump(exclude_defaults=True)}


def _brief(job_id: str, posting: JobPosting) -> dict[str, Any]:
    data = {k: v for k, v in posting.model_dump(include=set(_BRIEF_FIELDS)).items() if v not in (None, [], "")}
    return {"id": job_id, **data, "description": (posting.description or "")[:1500]}


def _sanitized(posting: JobPosting) -> tuple[JobPosting, list[str]]:
    """Testo esterno ripulito (caratteri invisibili, istruzioni nascoste) prima di mandarlo all'AI."""
    flags: list[str] = []
    data = posting.model_dump()
    for key in ("title", "company", "description"):
        if data.get(key):
            data[key], found = sanitize_external(data[key])
            flags += found
    return JobPosting(**data), flags


def _save_match(session: Session, match: JobMatch) -> JobMatch:
    current = session.get(JobMatch, match.job_id)
    if current is not None:
        match.status, match.discard_reason = current.status, current.discard_reason
        match.deep = match.deep or current.deep
    return session.merge(match)


def score_batch(session: Session, profile: Any, jobs: list[Job]) -> list[JobMatch]:
    """Valuta a lotti da 10 con il ruolo economico. Un annuncio senza risultato valido torna in coda una
    sola volta; se manca di nuovo resta senza punteggio (nessun punteggio inventato)."""
    queue = [(job, 0) for job in jobs]
    context = _context(profile)
    matches: list[JobMatch] = []
    while queue:
        batch, queue = queue[:BATCH_SIZE], queue[BATCH_SIZE:]
        postings = {str(i + 1): (job, tries, *_sanitized(JobPosting(**job.data)))
                    for i, (job, tries) in enumerate(batch)}
        result = run_role("valutatore_lotto",
                          {"annunci": [_brief(k, p) for k, (_, _, p, _) in postings.items()], **context},
                          profile_id=profile.id, session=session)
        answered = {str(r.get("id")): r for r in result.get("results") or []}
        for key, (job, tries, posting, cleaned) in postings.items():
            item = answered.get(key)
            if item is None:
                if tries == 0:
                    queue.append((job, 1))
                continue
            text = f"{posting.title or ''} {posting.description or ''}"
            scam = list(dict.fromkeys(scam_signals(posting, text) + list(item.get("scam_flags") or []) + cleaned))
            match = _save_match(session, score_job(profile, job.id, posting, ai_fit=int(item.get("fit", 0)),
                                                   pros=item.get("pros") or [], gaps=item.get("gaps") or [],
                                                   scam_flags=scam))
            job.status = "pronto"
            session.add(job)
            matches.append(match)
        session.commit()
    return matches


def deep_analyze(session: Session, profile: Any, job: Job) -> JobMatch | None:
    """Analisi completa con il Valutatore solo per gli annunci sopra soglia, una sola volta per annuncio."""
    current = session.get(JobMatch, job.id)
    if current is None or current.deep or current.score < SCORE_THRESHOLD:
        return None
    posting = JobPosting(**job.data)
    text = job.raw_text or "\n".join(x for x in (posting.title, posting.company, posting.location,
                                                  posting.description) if x)
    text, cleaned = sanitize_external(text)
    result = run_role("valutatore", {"annuncio": text[:20000], **_context(profile)},
                      profile_id=profile.id, session=session)
    extracted = {k: v for k, v in (result.get("posting") or {}).items() if k in JobPosting.model_fields}
    data = posting.model_dump()
    for key, value in extracted.items():
        if data.get(key) in (None, "", []) and value not in (None, "", []):
            data[key] = value
    posting = JobPosting(**data)
    job.data = {**job.data, **posting.model_dump()}
    scam = list(dict.fromkeys(current.scam_flags + list(result.get("scam_flags") or []) + cleaned))
    match = score_job(profile, job.id, posting, ai_fit=int(result.get("fit", 0)), pros=result.get("pros") or [],
                      gaps=result.get("gaps") or [], scam_flags=scam)
    match.deep = True
    match = _save_match(session, match)
    session.add(job)
    session.commit()
    return match
