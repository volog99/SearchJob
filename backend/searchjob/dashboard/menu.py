"""Contatori sulle voci del menu (prototipo: «Annunci 3»). Solo numeri veri, calcolati col voto di soglia di oggi."""

from typing import Any

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.applications.models import Application
from searchjob.jobs import min_score_for_vote
from searchjob.jobs.models import Job, JobMatch
from searchjob.settings.service import get_settings


class MenuCounts(BaseModel):
    annunci: int = 0  # annunci nuovi, usabili, non ancora candidati, con voto da avviso


def menu_counts(session: Session, profile: Any) -> MenuCounts:
    threshold = min_score_for_vote(get_settings(session).score_threshold)
    applied = set(session.exec(select(Application.job_id).where(Application.profile_id == profile.id)))
    rows = session.exec(select(Job.id, JobMatch.excluded_reasons).join(JobMatch, col(JobMatch.job_id) == col(Job.id))
                        .where(Job.profile_id == profile.id, Job.source != "spontanea", Job.source != "fuori", Job.active == True,  # noqa: E712
                               JobMatch.status == "nuovo", JobMatch.score >= threshold)).all()
    return MenuCounts(annunci=sum(1 for job_id, excluded in rows if not excluded and job_id not in applied))
