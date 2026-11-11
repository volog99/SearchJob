"""Voto di un sito di annunci dalle recensioni (spec Fonti intelligenti §5.2).

Meno di 5 recensioni: «n.d.» senza AI. Cache di 30 giorni per dominio. Le recensioni vanno al Cacciatore
come dati (passano da `run_role`, quindi da `pseudonymize()`)."""

import uuid
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from sqlmodel import Session, col, delete, select

from searchjob.ai.runner import AllModelsFailed, run_role
from searchjob.core import keys
from searchjob.core.vault import VaultLocked
from searchjob.jobs.limits import limits
from searchjob.jobs.models import SourceReputation, SourceReview
from searchjob.jobs.recipe_learn import NeedsCostConfirmation
from searchjob.jobs.reviews import Review, collect_reviews
from searchjob.privacy.sanitize import sanitize_external
from searchjob.settings.service import get_settings

MIN_REVIEWS = 5
CACHE_DAYS = 30
KEEP = 50
DISCARDED = "[estratto scartato: conteneva istruzioni rivolte all'AI]"
NA = "n.d.: meno di 5 recensioni trovate"


@dataclass
class Reputation:
    score: int | None
    summary: str
    tones: dict[str, int] = field(default_factory=dict)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _default_collect(session: Session) -> Callable[[str], list[Review]]:
    reddit = None
    if get_settings(session).reviews_reddit:
        try:
            creds = keys.get_key("reddit")
        except VaultLocked:
            creds = None
        if creds:
            import httpx

            from searchjob.jobs.sources.reddit import search_reddit

            def reddit(d: str) -> list:  # client aperto e chiuso a ogni ricerca
                keys.record_use(creds.get("_id"), 2)  # token + ricerca (§6.5)
                with httpx.Client(timeout=20) as client:
                    return search_reddit(d, client=client, creds=creds)
    return lambda domain: collect_reviews(domain, reddit=reddit)


def _cached(session: Session, row: SourceReputation) -> Reputation:
    tones = Counter(r.tone for r in session.exec(select(SourceReview).where(SourceReview.domain == row.domain))
                    if r.tone)
    return Reputation(row.score, row.summary, dict(tones))


def _save(session: Session, domain: str, reviews: list[Review], result: Reputation) -> Reputation:
    session.exec(delete(SourceReview).where(col(SourceReview.domain) == domain))  # type: ignore[call-overload]
    session.add_all(SourceReview(domain=domain, origin_site=r.origin_site, published_at=r.published_at,
                                 excerpt=r.excerpt, tone=r.tone, url=r.url) for r in reviews[:KEEP])
    session.merge(SourceReputation(domain=domain, score=result.score, summary=result.summary[:300],
                                   review_count=len(reviews), updated_at=datetime.now(UTC)))
    session.commit()
    return result


def _clean(reviews: list[Review]) -> list[Review]:
    """Estratti ripuliti; uno che contiene istruzioni rivolte all'AI resta nel conteggio ma senza il suo testo."""
    for review in reviews:
        text, flags = sanitize_external(review.excerpt or "")
        review.excerpt = DISCARDED if any("istruzione" in f for f in flags) else text
    return reviews


def reputation(session: Session, domain: str, *, confirmed: bool, profile_id: uuid.UUID,
               collect: Callable[[str], list[Review]] | None = None) -> Reputation:
    row = session.get(SourceReputation, domain)
    if row and datetime.now(UTC) - _aware(row.updated_at) < timedelta(days=CACHE_DAYS):
        return _cached(session, row)
    reviews = _clean((collect or _default_collect(session))(domain))[:KEEP]
    if len(reviews) < MIN_REVIEWS:
        return _save(session, domain, reviews, Reputation(None, NA))
    if limits(session).confirm_cost and not confirmed:
        raise NeedsCostConfirmation(sum(len(r.excerpt) for r in reviews) // 4 + 1_500)
    payload = {"compito": "recensioni", "sito": domain,
               "recensioni": [{"n": i + 1, "origine": r.origin_site, "testo": r.excerpt} for i, r in enumerate(reviews)]}
    try:
        out = run_role("cacciatore", payload, profile_id=profile_id, session=session, skills=["reviews"])
    except AllModelsFailed:
        return Reputation(None, "n.d.: valutazione non riuscita, riprova più tardi")
    rep = out.get("reputation") or {}
    score = rep.get("voto")
    if not isinstance(score, int) or not 1 <= score <= 10:
        return _save(session, domain, reviews, Reputation(None, "n.d.: valutazione non valida"))
    tones = list(rep.get("toni") or [])
    for review, tone in zip(reviews, tones, strict=False):
        review.tone = tone if tone in ("positivo", "neutro", "negativo") else None
    counted = Counter(r.tone for r in reviews if r.tone)
    return _save(session, domain, reviews, Reputation(score, str(rep.get("giudizio") or "")[:300], dict(counted)))
