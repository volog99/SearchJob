"""Mansione e requisiti per gli annunci già salvati (spec Dashboard §5): una tantum e idempotente.

Uso: `python -m searchjob.jobs.backfill`. Si aggiornano solo gli annunci ancora senza mansione."""

from sqlmodel import Session, select

from searchjob.jobs.models import Job, JobPosting
from searchjob.jobs.occupation import occupation
from searchjob.jobs.requirements import extract_requirements


def enrich(job: Job) -> None:
    """Calcolata una sola volta, alla normalizzazione dell'annuncio."""
    posting = JobPosting(**(job.data or {}))
    job.occupation_code, job.occupation_label = occupation(posting.title)
    text = "\n".join(x for x in (posting.title, posting.description, *posting.requirements, job.raw_text) if x)
    job.requirements, job.no_requirements = extract_requirements(text)


def backfill(session: Session) -> int:
    changed = 0
    for job in session.exec(select(Job).where(Job.occupation_label == None)):  # noqa: E711
        enrich(job)
        session.add(job)
        changed += 1
    session.commit()
    return changed


if __name__ == "__main__":
    from searchjob.core.db import engine

    with Session(engine) as session:
        print(f"Annunci aggiornati: {backfill(session)}")  # noqa: T201
