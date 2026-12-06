"""Ricerche salvate degli Annunci (spec otto funzioni §2.3): filtri con un nome e annunci nuovi dall'ultima apertura."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, Session, SQLModel, col, select

from searchjob.jobs.models import Job, JobMatch, JobPosting, is_listing
from searchjob.jobs.saved_filters import matches
from searchjob.jobs.site_learning import SiteLearning  # noqa: F401  (registra la tabella «Impara un sito»)


def _now() -> datetime:
    return datetime.now(UTC)


class SavedSearch(SQLModel, table=True):
    __tablename__ = "saved_search"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    profile_id: uuid.UUID = Field(foreign_key="profile.id", index=True, ondelete="CASCADE")
    name: str = Field(max_length=80)
    filters: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    position: int = 0
    # F12: quando si ripete da sola (manuale | automatica | giornaliera | settimanale), l'avviso dei nuovi e l'ultima
    # esecuzione; vuoti = «solo a mano», senza avviso, mai eseguita
    frequency: str = Field(default="manuale", max_length=16, sa_column_kwargs={"server_default": "manuale"})
    alert: bool = Field(default=False, sa_column_kwargs={"server_default": "0"})
    last_run_at: datetime | None = None
    last_seen_at: datetime = Field(default_factory=_now)
    created_at: datetime = Field(default_factory=_now)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def usable_rows(session: Session, profile: Any, since: datetime | None = None) -> list[dict[str, Any]]:
    """Gli annunci validi del profilo (attivi, non scartati né esclusi, mai le spontanee) nella forma dei filtri,
    arrivati dopo `since` se indicato. Li usano i «nuovi» delle ricerche salvate e la stima della nuova ricerca."""
    query = select(Job).where(Job.profile_id == profile.id, is_listing(), col(Job.active).is_(True))
    if since is not None:
        query = query.where(col(Job.created_at) > since)
    jobs = session.exec(query).all()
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
    return rows


def new_counts(session: Session, profile: Any, searches: list[SavedSearch],
               now: datetime | None = None) -> dict[uuid.UUID, int]:
    """Annunci arrivati dopo l'ultima apertura di ogni ricerca (validi, non scartati, che passano i filtri)."""
    if not searches:
        return {}
    now = now or _now()
    rows = usable_rows(session, profile, since=min(_aware(s.last_seen_at) for s in searches))
    return {s.id: sum(1 for r in rows if r["created_at"] > _aware(s.last_seen_at) and matches(r, s.filters, now))
            for s in searches}
