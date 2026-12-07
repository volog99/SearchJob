"""Aziende da non contattare (spec Candidature spontanee §2.1 punto 4 e §6): contattate da meno di 6 mesi,
blacklist delle preferenze, ex datori di lavoro, già candidato a un loro annuncio, blocchi permanenti."""

from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

from rapidfuzz import fuzz
from sqlmodel import Session, col, select

from searchjob.applications.models import Application
from searchjob.companies.dedup import SIMILAR, normalize_name
from searchjob.companies.models import (
    Company,
    CompanyBlock,
    CompanyCandidate,
    CompanyPreferred,
    Outreach,
)
from searchjob.jobs.models import Job
from searchjob.profiles import Preferences, Sheet
from searchjob.settings.service import get_settings

REASONS = {"do_not_contact": "Bloccata: non contattare (lo ha chiesto l'azienda)",
           "blacklist": "Bloccata: nella tua blacklist"}


def _like(a: str, b: str) -> bool:
    return bool(a and b) and fuzz.ratio(a, b) >= SIMILAR


def _matches(company: Company, other: Company | CompanyBlock | CompanyPreferred) -> bool:
    if company.domain and other.domain:
        return company.domain == other.domain
    return _like(company.name_norm, other.name_norm)


def save_companies(session: Session, profile: Any, candidates: list[CompanyCandidate]) -> list[Company]:
    """Salva o aggiorna le aziende del profilo (stesso dominio, place_id o nome normalizzato)."""
    existing = list(session.exec(select(Company).where(Company.profile_id == profile.id)))
    saved: list[Company] = []
    for cand in candidates:
        norm = normalize_name(cand.name)
        row = next((c for c in existing if (cand.domain and c.domain == cand.domain)
                    or (cand.place_id and c.place_id == cand.place_id)
                    or (norm and c.name_norm == norm and (not cand.domain or not c.domain))), None)
        if row is None:
            row = Company(profile_id=profile.id)
            existing.append(row)
        for key, value in cand.model_dump(exclude={"found_by"}).items():
            if value not in (None, "") and not getattr(row, key):
                setattr(row, key, value)
        row.found_by = list(dict.fromkeys([*(row.found_by or []), *cand.found_by]))
        row.name_norm = normalize_name(row.name) or row.name_norm
        session.add(row)
        saved.append(row)
    session.commit()
    for row in saved:
        session.refresh(row)
    return list({row.id: row for row in saved}.values())


def block(session: Session, profile: Any, company: Company, reason: str) -> CompanyBlock:
    row = CompanyBlock(profile_id=profile.id, company_id=company.id, domain=company.domain,
                       name_norm=company.name_norm, reason=reason)
    session.add(row)
    session.commit()
    return row


def excluded(session: Session, profile: Any, company: Company, *, now: datetime | None = None,
             job_applications: bool = True, recontact: bool = True) -> str | None:
    """Perché non contattare l'azienda (`None` = si può). `job_applications=False` (invio automatico, spec dell'invio
    §6.1): le candidature agli annunci non escludono per sempre, l'attesa tra due la decide il claim.
    `recontact=False` (sollecito): continua un contatto già fatto, la regola dei 6 mesi non vale."""
    now = now or datetime.now(UTC)
    for b in session.exec(select(CompanyBlock).where(CompanyBlock.profile_id == profile.id)):
        if b.company_id == company.id or _matches(company, b):
            return REASONS.get(b.reason, "Bloccata")
    prefs = Preferences.model_validate(profile.preferences or {})
    if any(_like(company.name_norm, normalize_name(n)) for n in prefs.companies_excluded):
        return "Esclusa nelle preferenze"
    sheet = Sheet.model_validate(profile.sheet or {})
    if any(_like(company.name_norm, normalize_name(w.name or "")) for w in sheet.work):
        return "Ex datore di lavoro"
    months = get_settings(session).spont_recontact_months
    since = now - timedelta(days=30 * months)
    rows = session.exec(select(Outreach, Company).join(Company, col(Company.id) == col(Outreach.company_id))
                        .where(Outreach.profile_id == profile.id, Outreach.sent_at != None,  # noqa: E711
                               col(Outreach.status).in_(("sent", "closed")))).all()
    for out, other in rows if recontact else []:
        sent = out.sent_at if out.sent_at.tzinfo else out.sent_at.replace(tzinfo=UTC)  # type: ignore[union-attr]
        if sent >= since and (other.id == company.id or _matches(company, other)):
            again = sent + timedelta(days=30 * months)
            return f"Contattata il {sent:%d/%m/%Y}: si può ricontattare dal {again:%d/%m/%Y}"
    if not job_applications:
        return None
    for job in session.exec(select(Job).join(Application, col(Application.job_id) == col(Job.id))
                            .where(Application.profile_id == profile.id,
                                   Job.source != "spontanea")):  # le spontanee seguono la regola dei 6 mesi
        domain = (urlsplit(job.url or "").hostname or "").removeprefix("www.")
        if (company.domain and domain == company.domain) or _like(company.name_norm,
                                                                  normalize_name((job.data or {}).get("company") or "")):
            return "Già candidato a un loro annuncio"
    return None
