"""Aziende preferite del capo (spec dell'invio §6.6): per loro SearchJob prepara tutto, ma l'invio aspetta la sua
conferma anche in «Da solo». Il nome si riconosce come in `exclusions.excluded`; un'azienda esclusa resta esclusa
(chi invia controlla prima `excluded`). Elenco vuoto: nulla cambia."""

import uuid
from typing import Any

from sqlmodel import Session, col, select

from searchjob.companies.dedup import normalize_name
from searchjob.companies.exclusions import _matches
from searchjob.companies.models import Company, CompanyPreferred


def listed(session: Session, profile_id: uuid.UUID) -> list[CompanyPreferred]:
    return list(session.exec(select(CompanyPreferred).where(CompanyPreferred.profile_id == profile_id)
                             .order_by(col(CompanyPreferred.created_at))))


def _find(session: Session, profile: Any, company: Company) -> CompanyPreferred | None:
    return next((row for row in listed(session, profile.id)
                 if row.company_id == company.id or _matches(company, row)), None)


def preferred(session: Session, profile: Any, company: Company) -> bool:
    return _find(session, profile, company) is not None


def add(session: Session, profile: Any, *, name: str = "", company: Company | None = None) -> CompanyPreferred:
    """Aggiunge un'azienda salvata o un nome scritto a mano; se c'è già restituisce quella riga."""
    saved = company is not None
    if company is None:
        company = Company(profile_id=profile.id, name=name.strip(), name_norm=normalize_name(name))
        if not company.name_norm:
            raise ValueError("Scrivi il nome dell'azienda")
    if row := _find(session, profile, company):
        return row
    row = CompanyPreferred(profile_id=profile.id, company_id=company.id if saved else None, domain=company.domain,
                           name=company.name, name_norm=company.name_norm)
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def remove(session: Session, row: CompanyPreferred) -> None:
    session.delete(row)
    session.commit()
