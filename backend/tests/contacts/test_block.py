"""Blocco «Non contattare» (spec Contatti §6): si estende all'azienda e ferma le spontanee."""

from sqlmodel import Session, select

from searchjob.companies.exclusions import excluded, save_companies
from searchjob.companies.models import CompanyCandidate, CompanyContact
from searchjob.companies.outreach import _email
from searchjob.contacts.service import (
    ContactIn,
    LinkIn,
    blocked_reason,
    set_status,
    upsert_contact,
)
from searchjob.profiles.models import Profile

from .test_cleanup import _setup


def _company(db: Session, p: Profile, domain: str = "ditta-blocco.it"):  # noqa: ANN202
    [company] = save_companies(db, p, [CompanyCandidate(name="Ditta Blocco", domain=domain, found_by=["web"])])
    db.add(CompanyContact(company_id=company.id, kind="email", value=f"info@{domain}"))
    db.commit()
    return company


def test_block_extends_to_company(db: Session) -> None:
    p, _, _ = _setup(db)
    company = _company(db, p)
    contact = upsert_contact(db, p.id, ContactIn(email="info@ditta-blocco.it", company_id=company.id),
                             LinkIn(origin="sito_aziendale", company_id=company.id))
    assert excluded(db, p, company) is None
    set_status(db, p, contact, "do_not_contact")
    assert excluded(db, p, company) is not None
    assert blocked_reason(db, p.id, email="INFO@ditta-blocco.it")


def test_blocked_address_without_company_not_chosen(db: Session) -> None:
    p, _, _ = _setup(db)
    company = _company(db, p, "ditta-due-blocco.it")
    contact = upsert_contact(db, p.id, ContactIn(email="info@ditta-due-blocco.it"), None)
    assert _email(db, company) == "info@ditta-due-blocco.it"
    set_status(db, p, contact, "do_not_contact")
    assert _email(db, company) is None
    assert blocked_reason(db, p.id, phone="333 000 0000") is None
    set_status(db, p, contact, "normal")
    assert _email(db, company) == "info@ditta-due-blocco.it"
    _ = select
