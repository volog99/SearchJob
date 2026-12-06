"""Punteggio finale: 70% affinità AI + 30% ATS, più gli aggiustamenti delle preferenze; segnali di truffa."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session

from searchjob.ai.runner import AllModelsFailed, ResponseTruncated, run_role
from searchjob.core import clock
from searchjob.jobs.age_limit import age_limit_note
from searchjob.jobs.ats import ats_score
from searchjob.jobs.ccnl import ccnl_labels
from searchjob.jobs.clean import clean_posting
from searchjob.jobs.contacts import extract_contacts, strip_contacts
from searchjob.jobs.legal import legal
from searchjob.jobs.levels import reliability_view, requirement_cap
from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.jobs.protected import protected_label, protected_marker
from searchjob.jobs.requirements_check import check_requirement
from searchjob.jobs.rules import hard_exclusions, soft_adjustment
from searchjob.jobs.salary import posting_net
from searchjob.jobs.scam import scam_signals  # noqa: F401  (alias storico)
from searchjob.jobs.staleness import quality_signals, staleness
from searchjob.jobs.vote import min_score_for_vote
from searchjob.privacy import sanitize_external
from searchjob.profiles import Preferences, Sheet
from searchjob.profiles.protected import get_category
from searchjob.settings.models import AppSettings
from searchjob.settings.service import get_settings

HOME_FREE_MINUTES = 15


def home_score(score: int | None, minutes: int | None) -> int | None:
    """Ordine «Migliori vicino a casa» (F9): un punto in meno per ogni minuto oltre i 15; senza tragitto il punteggio."""
    if score is None or minutes is None:
        return score
    return max(0, score - max(0, minutes - HOME_FREE_MINUTES))


def score_job(profile: Any, job_id: uuid.UUID, posting: JobPosting, *, ai_fit: int, pros: list[str],
              gaps: list[str], scam_flags: list[str], cfg: AppSettings | None = None,
              now: datetime | None = None, requirements: list[dict] | None = None,
              origins: dict[str, list[str]] | None = None, protected: str | None = None) -> JobMatch:
    sheet = Sheet.model_validate(profile.sheet or {})
    prefs = Preferences.model_validate(profile.preferences or {})
    ats = ats_score(sheet, posting)
    origin = sheet.basics.location.city
    from searchjob.jobs.learning import learned_adjustments

    cfg = cfg or AppSettings()
    soft = soft_adjustment(posting, prefs, origin, learned_adjustments(profile), levels=cfg.criteria_levels,
                           sheet=sheet, now=now)  # R9: i livelli dei criteri (F3-F5)
    reliability = reliability_view(cfg, cfg.reliability_levels)  # R9: i livelli dell'affidabilità (F6)
    pros_origin = (origins or {}).get("pros") or []
    if soft > 0 and pros_origin and all(o == "stima" for o in pros_origin):
        soft //= 2  # preferenze morbide: niente bonus pieno su motivi solo stimati (spec AA §4)
    final = round(0.7 * max(0, min(100, ai_fit)) + 0.3 * ats.score) + soft
    labels = staleness(posting.posted_at, posting.posted_dates, now or datetime.now(UTC), reliability)
    final -= sum(int(lbl["malus"]) for lbl in labels)
    quality = quality_signals(posting.model_dump(), reliability)  # R9 (F6): gli stessi segnali di `refresh_labels`
    labels += quality
    final -= sum(int(lbl["malus"]) for lbl in quality)
    ral = posting.salary_max or posting.salary_min
    is_ral = bool(ral) and (posting.salary_unit == "ral" or (ral or 0) >= 10_000)
    ad_text = f"{posting.title or ''} {posting.description or ''}"
    ccnl_info = ccnl_labels(ad_text, ral if is_ral else None, reliability)
    labels += ccnl_info
    final -= sum(int(lbl["malus"]) for lbl in ccnl_info)
    if is_ral and (net := posting_net(posting)):
        labels.append({"kind": "netto", "malus": 0, "notes": net.notes,
                       "text": f"≈ {net.value:,.0f} € netti al mese (stima)".replace(",", ".")})
    if protected_info := protected_label(protected_marker(ad_text), protected, cfg.protected_bonus):
        labels.append(protected_info)
        final -= int(protected_info["malus"])
    if not (posting.salary_min or posting.salary_max or getattr(posting, "salary_text", None)):
        labels.append({"kind": "retribuzione", "text": legal()["dlgs_96_2026"]["etichetta_retribuzione"], "malus": 0})
    checked = [{**r, "stato": check_requirement(r, sheet)} for r in requirements or [] if isinstance(r, dict)]
    for r in checked:
        if r.get("obbligatorio") and r["stato"] == "missing":
            labels.append({"kind": "requisito_mancante", "text": f"✗ Requisito mancante: {r.get('valore')}", "malus": 0})
            final = min(final, requirement_cap(cfg, cfg.criteria_levels))
        elif r.get("obbligatorio") and r["stato"] == "unknown":
            labels.append({"kind": "da_verificare", "text": f"? Da verificare: {r.get('valore')}", "malus": 0})
    age_note = age_limit_note(ad_text, sheet.basics.birthDate, clock.today_rome())
    if age_note:
        gaps = [*gaps, age_note]  # solo nel «Perché» (F10): nessun cambio di punteggio
    return JobMatch(job_id=job_id, profile_id=profile.id, score=max(0, min(100, final)), ai_fit=ai_fit,
                    labels=labels, requirements=checked, origins=origins or {},
                    ats_score=ats.score, pros=pros, gaps=gaps + [f"Manca: {m}" for m in ats.missing[:5]],
                    scam_flags=scam_flags, excluded_reasons=hard_exclusions(posting, prefs, sheet))


BATCH_SIZE = 10
SCORE_THRESHOLD = 70  # predefinito; il valore vero è in AppSettings. Sopra soglia: analisi approfondita e notifica (spec §7)
_BRIEF_FIELDS = ("title", "company", "location", "comune", "contract", "schedule", "salary_min", "salary_max",
                 "salary_unit", "requirements")


def _context(profile: Any) -> dict[str, Any]:
    sheet = Sheet.model_validate(profile.sheet or {})
    prefs = Preferences.model_validate(profile.preferences or {})
    return {"profilo": sheet.model_dump(mode="json", exclude_none=True),
            "preferenze": prefs.for_ai()}


def _brief(job_id: str, posting: JobPosting) -> dict[str, Any]:
    data = {k: v for k, v in posting.model_dump(include=set(_BRIEF_FIELDS)).items() if v not in (None, [], "")}
    return {"id": job_id, **data, "description": (posting.description or "")[:1500]}


_sanitized = clean_posting  # nome storico usato in questo file


def _save_match(session: Session, match: JobMatch) -> JobMatch:
    current = session.get(JobMatch, match.job_id)
    if current is not None:
        match.status, match.discard_reason = current.status, current.discard_reason
        match.deep = match.deep or current.deep
    return session.merge(match)


def _origins(item: dict) -> dict[str, list[str]]:
    return {k: list(item.get(f"{k}_origine") or []) for k in ("pros", "gaps") if item.get(f"{k}_origine")}


def score_batch(session: Session, profile: Any, jobs: list[Job]) -> list[JobMatch]:
    """Valuta a lotti da 10 con il ruolo economico. Un annuncio senza risultato valido torna in coda una
    sola volta; se manca di nuovo resta senza punteggio (nessun punteggio inventato). Se la risposta resta
    troncata il lotto si dimezza (fino a un annuncio solo, poi errore chiaro)."""
    queue = [(job, 0) for job in jobs]
    context = _context(profile)
    matches: list[JobMatch] = []
    size = BATCH_SIZE
    while queue:
        batch, queue = queue[:size], queue[size:]
        postings = {str(i + 1): (job, tries, *_sanitized(JobPosting(**job.data)))
                    for i, (job, tries) in enumerate(batch)}
        try:
            result = run_role("valutatore_lotto",
                              {"annunci": [_brief(k, p) for k, (_, _, p, _) in postings.items()], **context},
                              profile_id=profile.id, session=session)
        except ResponseTruncated as exc:
            if len(batch) > 1:
                size, queue = max(1, len(batch) // 2), batch + queue
                continue
            exc.partial = matches  # type: ignore[attr-defined]
            raise
        except AllModelsFailed as exc:
            exc.partial = matches  # type: ignore[attr-defined]
            raise
        answered = {str(r.get("id")): r for r in result.get("results") or []}
        for key, (job, tries, posting, cleaned) in postings.items():
            item = answered.get(key)
            if item is None:
                if tries == 0:
                    queue.append((job, 1))
                continue
            text = f"{posting.title or ''} {posting.description or ''}"
            scam = list(dict.fromkeys(scam_signals(posting, text) + list(item.get("scam_flags") or []) + cleaned))
            match = _save_match(session, score_job(profile, job.id, posting, cfg=get_settings(session), protected=get_category(profile.id), ai_fit=int(item.get("fit", 0)),
                                                   pros=item.get("pros") or [], gaps=item.get("gaps") or [],
                                                   scam_flags=scam, requirements=item.get("requisiti"),
                                                   origins=_origins(item)))
            job.status = "pronto"
            session.add(job)
            matches.append(match)
        session.commit()
    return matches


def deep_analyze(session: Session, profile: Any, job: Job) -> JobMatch | None:
    """Analisi completa con il Valutatore solo per gli annunci sopra soglia, una sola volta per annuncio."""
    current = session.get(JobMatch, job.id)
    if current is None or current.deep or current.score < min_score_for_vote(get_settings(session).score_threshold):
        return None
    posting = JobPosting(**job.data)
    text = job.raw_text or "\n".join(x for x in (posting.title, posting.company, posting.location,
                                                  posting.description) if x)
    text, cleaned = sanitize_external(text)
    if not posting.apply_email and (emails := [c.value for c in extract_contacts(text, "") if c.kind == "email"]):
        posting.apply_email = emails[0]  # trovata in locale: il testo all'AI non contiene contatti
    text = strip_contacts(text)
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
    match = score_job(profile, job.id, posting, cfg=get_settings(session), protected=get_category(profile.id), ai_fit=int(result.get("fit", 0)), pros=result.get("pros") or [],
                      gaps=result.get("gaps") or [], scam_flags=scam, requirements=result.get("requisiti"),
                      origins=_origins(result))
    match.deep = True
    match = _save_match(session, match)
    session.add(job)
    session.commit()
    return match
