"""Servizi sulle aziende salvate: contatti dal sito ufficiale (robots rispettato)."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from sqlmodel import Session, col, delete, select

from searchjob.companies.models import Company, CompanyContact
from searchjob.jobs.contacts import company_site_contacts


def company_contacts(session: Session, company: Company,
                     fetch: Callable[[str], str] | None = None) -> list[CompanyContact]:
    """Contatti pubblicati dall'azienda (Lavora con noi, Contatti, Team); sostituiscono quelli precedenti."""
    if not company.domain:
        return []
    found = company_site_contacts(company.domain, fetch)
    session.exec(delete(CompanyContact).where(col(CompanyContact.company_id) == company.id))  # type: ignore[call-overload]
    rows = [CompanyContact(company_id=company.id, kind=c.kind, value=c.value, origin=c.origin,
                           source_url=c.source_url, found_at=datetime.now(UTC)) for c in found]
    session.add_all(rows)
    session.commit()
    from searchjob.contacts.ingest import (
        ingest_company,  # rubrica unica (spec Contatti §2)
    )

    ingest_company(session, company, rows)
    return rows


def agency_recalls(session: Session, profile_id: uuid.UUID, now: datetime) -> list[tuple[str, uuid.UUID, int]]:
    """Agenzie da richiamare oggi (giornata italiana), come (nome, id dell'azienda, ogni quanti giorni)."""
    from searchjob.companies.agency import next_recall
    from searchjob.companies.agency import today as agency_today
    from searchjob.companies.models import AgencyEnrollment

    rows = session.exec(select(AgencyEnrollment, Company.name)
                        .join(Company, col(Company.id) == col(AgencyEnrollment.company_id))
                        .where(AgencyEnrollment.profile_id == profile_id)).all()
    return [(name, row.company_id, row.recall_every_days) for row, name in rows
            if (due := next_recall(row)) and due <= agency_today(now)]
