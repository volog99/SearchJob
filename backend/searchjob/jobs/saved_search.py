"""Ricerche salvate degli Annunci (spec otto funzioni §2.3): filtri con un nome e annunci nuovi dall'ultima apertura."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, Session, SQLModel, col, select

from searchjob.jobs.models import Job, JobMatch, JobPosting
from searchjob.jobs.saved_filters import matches


def _now() -> datetime:
    return datetime.now(UTC)


class SavedSearch(SQLModel, table=True):
    __tablename__ = "saved_search"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    name: str = Field(max_length=80)
    filters: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    position: int = 0
    last_seen_at: datetime = Field(default_factory=_now)
    created_at: datetime = Field(default_factory=_now)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def new_counts(session: Session, profile: Any, searches: list[SavedSearch],
               now: datetime | None = None) -> dict[uuid.UUID, int]:
    """Annunci arrivati dopo l'ultima apertura di ogni ricerca (validi, non scartati, che passano i filtri)."""
    if not searches:
        return {}
    now = now or _now()
    oldest = min(_aware(s.last_seen_at) for s in searches)
    jobs = session.exec(select(Job).where(Job.profile_id == profile.id, Job.source != "spontanea",
                                          col(Job.active).is_(True), col(Job.created_at) > oldest)).all()
    from searchjob.commute.service import (
        minutes_for,  # import ritardato: il tragitto importa molto
    )

    minutes = minutes_for(session, profile, {j.id: JobPosting.model_validate(j.data or {}) for j in jobs}) if jobs else {}
    rows: list[dict[str, Any]] = []
    for job in jobs:
        match = session.get(JobMatch, job.id)
        if match and (match.excluded_reasons or match.status == "scartato"):
            continue
        rows.append({"data": job.data or {}, "source": job.source, "created_at": _aware(job.created_at),
                     "occupation_label": job.occupation_label, "score": match.score if match else None,
                     "commute_minutes": minutes.get(job.id)})
    return {s.id: sum(1 for r in rows if r["created_at"] > _aware(s.last_seen_at) and matches(r, s.filters, now))
            for s in searches}
