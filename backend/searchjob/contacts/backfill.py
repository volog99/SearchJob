"""Importazione nella rubrica dei contatti salvati prima della Fase 6 (JobContact, CompanyContact).
Idempotente: annunci e aziende già collegati alla rubrica si saltano. Gira con la pulizia giornaliera."""

from datetime import UTC, datetime, timedelta

from sqlmodel import Session, col, select

from searchjob.contacts.ingest import JOB_CONTACT_DAYS, ingest_company, ingest_job
from searchjob.contacts.models import ContactLink


def import_existing(session: Session, now: datetime | None = None) -> int:
    from searchjob.applications.models import Application
    from searchjob.companies.models import Company, CompanyContact
    from searchjob.jobs.models import Job, JobContact

    now = now or datetime.now(UTC)
    imported = 0
    done_jobs = set(session.exec(select(ContactLink.job_id).where(col(ContactLink.job_id) != None)))  # noqa: E711
    rows_by_job: dict = {}
    for row in session.exec(select(JobContact).where(col(JobContact.job_id).not_in(done_jobs) if done_jobs else True)):
        rows_by_job.setdefault(row.job_id, []).append(row)
    for job_id, rows in rows_by_job.items():
        job = session.get(Job, job_id)
        if job is None:
            continue
        found = max((r.found_at if r.found_at.tzinfo else r.found_at.replace(tzinfo=UTC)) for r in rows)
        expires = found + timedelta(days=JOB_CONTACT_DAYS)
        applied = session.exec(select(Application).where(Application.job_id == job_id)).first() is not None
        if expires <= now and not applied:
            continue  # sarebbe già scaduto: non si importa
        for contact in ingest_job(session, job, rows):
            contact.expires_at = None if applied else min(contact.expires_at or expires, expires)
            session.add(contact)
            imported += 1
        session.commit()
    done_companies = set(session.exec(select(ContactLink.company_id).where(col(ContactLink.company_id) != None)))  # noqa: E711
    rows_by_company: dict = {}
    for row in session.exec(select(CompanyContact)):
        if row.company_id not in done_companies:
            rows_by_company.setdefault(row.company_id, []).append(row)
    for company_id, rows in rows_by_company.items():
        company = session.get(Company, company_id)
        if company is not None:
            imported += len(ingest_company(session, company, rows))
    return imported
