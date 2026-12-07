"""Panoramica per azienda (R10a, voce 22): annunci aperti, candidature e contatti raggruppati per nome normalizzato.
Le aziende degli annunci esistono solo come testo in `Job.data`: la chiave è `normalize_name`, non un id."""

import uuid
from datetime import UTC, datetime

from pydantic import BaseModel
from sqlmodel import Session, col, select

from searchjob.applications.models import Application
from searchjob.companies.agency import AgencyOut, to_out
from searchjob.companies.dedup import normalize_name
from searchjob.companies.models import AgencyEnrollment, Company, CompanyBlock, Outreach
from searchjob.contacts.models import Contact, ContactEvent
from searchjob.jobs import detect_ats
from searchjob.jobs.models import Job, JobMatch


class OverviewJob(BaseModel):
    id: uuid.UUID
    title: str | None
    source: str
    score: int
    posted_at: datetime | None


class OverviewApplication(BaseModel):
    id: uuid.UUID
    title: str | None
    status: str
    sent_at: datetime | None
    channel: str


class OverviewContact(BaseModel):
    id: uuid.UUID
    name: str | None
    role: str | None


class OverviewForm(BaseModel):
    system: str  # greenhouse, lever, workday…
    tenant: str


class CompanyRow(BaseModel):
    key: str  # nome normalizzato
    aliases: list[str]
    name: str
    company_id: uuid.UUID | None
    sector: str | None = None
    municipality: str | None = None
    domain: str | None = None
    jobs: list[OverviewJob]
    applications: list[OverviewApplication]
    contacts: list[OverviewContact]
    forms: list[OverviewForm]  # sistema di candidatura riconosciuto dai link degli annunci (F47)
    last_contact: datetime | None
    excluded: bool
    notes: str | None
    agency: AgencyOut | None


class _Acc:
    def __init__(self, key: str, name: str) -> None:
        self.key, self.name = key, name
        self.company: Company | None = None
        self.jobs: list[OverviewJob] = []
        self.apps: list[OverviewApplication] = []
        self.contacts: list[OverviewContact] = []
        self.forms: dict[tuple[str, str], OverviewForm] = {}
        self.dates: list[datetime] = []
        self.aliases: set[str] = set()  # come è scritta nei vari annunci e contatti: i link dall'esterno la cercano così
        self.active = False  # ha un'attività: sennò un'azienda trovata e mai toccata non entra nell'elenco


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def overview(session: Session, profile_id: uuid.UUID, now: datetime | None = None) -> list[CompanyRow]:
    now = now or datetime.now(UTC)
    groups: dict[str, _Acc] = {}

    def group(name: str | None) -> _Acc | None:
        key = normalize_name(name or "")
        if not key:
            return None
        acc = groups.setdefault(key, _Acc(key, (name or "").strip()))
        acc.aliases.add((name or "").strip())
        return acc

    companies = list(session.exec(select(Company).where(Company.profile_id == profile_id)))
    by_id = {c.id: c for c in companies}
    for c in companies:
        acc = group(c.name)
        if acc is not None:
            acc.company, acc.name = c, c.name
    jobs = session.exec(select(Job, JobMatch).join(JobMatch, col(JobMatch.job_id) == col(Job.id))
                        .where(JobMatch.profile_id == profile_id, col(JobMatch.status) != "scartato",
                               col(Job.active).is_(True))).all()
    for job, match in jobs:
        acc = group((job.data or {}).get("company"))
        if acc is None:
            continue
        acc.active = True
        acc.jobs.append(OverviewJob(id=job.id, title=(job.data or {}).get("title"), source=job.source,
                                    score=match.score, posted_at=job.posted_at))
        found = detect_ats((job.data or {}).get("apply_url") or job.url)
        if found:
            acc.forms.setdefault(found, OverviewForm(system=found[0], tenant=found[1]))
    apps = session.exec(select(Application, Job).join(Job, col(Job.id) == col(Application.job_id))
                        .where(Application.profile_id == profile_id)).all()
    for app, job in apps:
        acc = group((job.data or {}).get("company"))
        if acc is None:
            continue
        acc.active = True
        acc.apps.append(OverviewApplication(id=app.id, title=(job.data or {}).get("title"), status=app.status,
                                            sent_at=app.sent_at, channel=app.channel))
        if app.sent_at:
            acc.dates.append(_aware(app.sent_at))
    people = list(session.exec(select(Contact).where(Contact.profile_id == profile_id)))
    events = session.exec(select(ContactEvent.contact_id, ContactEvent.at)
                          .where(col(ContactEvent.contact_id).in_([p.id for p in people]),
                                 ContactEvent.at <= now)).all() if people else []
    event_dates: dict[uuid.UUID, list[datetime]] = {}  # una volta per contatto, non contatti x eventi
    for cid, at in events:
        event_dates.setdefault(cid, []).append(_aware(at))
    for person in people:
        linked = by_id.get(person.company_id) if person.company_id else None
        acc = group(linked.name if linked else person.company_name)
        if acc is None:
            continue
        acc.active = True
        acc.contacts.append(OverviewContact(id=person.id, name=person.name, role=person.role))
        acc.dates += event_dates.get(person.id, [])
    for sent in session.exec(select(Outreach).where(Outreach.profile_id == profile_id,
                                                    col(Outreach.sent_at).is_not(None))):
        company = by_id.get(sent.company_id)
        acc = group(company.name) if company else None
        if acc is not None and sent.sent_at:
            acc.active = True
            acc.dates.append(_aware(sent.sent_at))
    blocks = list(session.exec(select(CompanyBlock).where(CompanyBlock.profile_id == profile_id)))
    agencies = {a.company_id: a for a in session.exec(select(AgencyEnrollment)
                                                      .where(AgencyEnrollment.profile_id == profile_id))}
    rows = []
    for acc in groups.values():
        company = acc.company
        blocked = any(b.name_norm == acc.key or (company and b.company_id == company.id) for b in blocks)
        agency = agencies.get(company.id) if company else None
        if not (acc.active or blocked or agency or (company and company.notes)):
            continue
        rows.append(CompanyRow(
            key=acc.key, aliases=sorted(acc.aliases), name=acc.name, company_id=company.id if company else None,
            sector=company.sector if company else None, municipality=company.municipality if company else None,
            domain=company.domain if company else None, jobs=acc.jobs, applications=acc.apps,
            contacts=acc.contacts, forms=list(acc.forms.values()), last_contact=max(acc.dates, default=None),
            excluded=blocked, notes=company.notes if company else None,
            agency=to_out(agency, now) if agency else None))
    return sorted(rows, key=lambda r: r.name.lower())


def find_or_create(session: Session, profile_id: uuid.UUID, name: str) -> Company:
    """L'azienda del profilo con questo nome normalizzato; se non c'è la crea (per note e blocco di un'azienda che
    finora esisteva solo come testo negli annunci)."""
    key = normalize_name(name)
    row = session.exec(select(Company).where(Company.profile_id == profile_id, Company.name_norm == key)).first()
    if row is None:
        row = Company(profile_id=profile_id, name=name.strip(), name_norm=key, found_by=["manuale"])
        session.add(row)
        session.commit()
        session.refresh(row)
    return row


def unblock(session: Session, company: Company) -> int:
    """Toglie i blocchi di quell'azienda (per id, o per nome normalizzato); restituisce quanti ne ha tolti."""
    rows = [b for b in session.exec(select(CompanyBlock).where(CompanyBlock.profile_id == company.profile_id))
            if b.company_id == company.id or (company.name_norm and b.name_norm == company.name_norm)]
    for row in rows:
        session.delete(row)
    session.commit()
    return len(rows)
