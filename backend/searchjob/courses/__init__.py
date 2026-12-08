"""Corsi gratuiti e finanziati per le lacune (spec Corsi gratuiti)."""

from datetime import datetime
from typing import Any


def saved_courses(session: Any, profile: Any, query: str, now: datetime) -> list[Any]:
    """I corsi già trovati e ancora validi per una competenza, filtrati e ordinati come nella pagina Corsi."""
    from sqlmodel import select

    from searchjob.courses import search
    from searchjob.courses.models import CourseResult

    gap = search.key_of(query)
    rows = session.exec(select(CourseResult).where(CourseResult.profile_id == profile.id, CourseResult.gap == gap))
    fresh = {r.url: r for r in rows if search.aware(r.found_at) > now - search.KEEP}
    return search.present(profile, list(fresh.values()), (gap,), now)[0]
