"""Candidature spontanee → «Trova aziende» (spec Candidature spontanee §2.1 e §3)."""

import uuid
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import col, select

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.companies import auto_find as _auto_find  # noqa: F401  (registra la ricerca automatica)
from searchjob.companies.dedup import normalize_name
from searchjob.companies.exclusions import block, excluded, save_companies
from searchjob.companies.find import MissingInput, find_companies
from searchjob.companies.finders.manual import parse as parse_manual
from searchjob.companies.manual_queue import manual_done
from searchjob.companies.models import (
    Company,
    CompanyContact,
    CompanyPreferred,
    Outreach,
)
from searchjob.companies.outreach import approve, enqueue
from searchjob.companies.overview import CompanyRow, find_or_create, overview, unblock
from searchjob.companies.preferred import add as add_name
from searchjob.companies.preferred import listed as list_names
from searchjob.companies.preferred import remove as remove_name
from searchjob.companies.sectors import all_sectors
from searchjob.companies.service import company_contacts
from searchjob.jobs.models import SourceReputation
from searchjob.jobs.recipe_learn import NeedsCostConfirmation
from searchjob.jobs.reputation import reputation
from searchjob.models import Message
from searchjob.profiles.models import get_owned_profile
from searchjob.settings.service import get_settings

router = APIRouter(tags=["companies"])


class CompanyFindIn(BaseModel):
    sector: str | None = None
    comune: str | None = None
    radius_km: float | None = None
    elenco: str | None = None  # aziende incollate a mano, una per riga


class CompanyOut(BaseModel):
    company: Company
    excluded: str | None
    contacts: list[CompanyContact]
    score: int | None = None
    summary: str = ""


class CompanyFindOut(BaseModel):
    companies: list[CompanyOut]
    warnings: list[str]
    attribution: str


class CompanyReputationIn(BaseModel):
    company_ids: list[uuid.UUID]
    confirmed: bool = False


class CompanyBlockIn(BaseModel):
    reason: Literal["do_not_contact", "blacklist"] = "blacklist"


def _out(session: Any, profile: Any, company: Company) -> CompanyOut:
    rep = session.get(SourceReputation, company.domain) if company.domain else None
    contacts = list(session.exec(select(CompanyContact).where(CompanyContact.company_id == company.id)))
    return CompanyOut(company=company, excluded=excluded(session, profile, company), contacts=contacts,
                      score=rep.score if rep else None, summary=rep.summary if rep else "")


def _owned_company(session: Any, user: Any, company_id: uuid.UUID) -> tuple[Any, Company]:
    company = session.get(Company, company_id)
    if company is None:
        raise HTTPException(404, "Azienda non trovata")
    return get_owned_profile(session, user, company.profile_id), company


class SectorOut(BaseModel):
    key: str
    nome: str


@router.get("/companies/sectors", response_model=list[SectorOut])
def list_sectors(_: CurrentUser) -> list[SectorOut]:
    return [SectorOut(key=s.key, nome=s.nome) for s in all_sectors()]


@router.post("/profiles/{profile_id}/companies/find", response_model=CompanyFindOut)
def find(profile_id: uuid.UUID, body: CompanyFindIn, session: SessionDep, user: CurrentUser) -> CompanyFindOut:
    profile = get_owned_profile(session, user, profile_id)
    manual = parse_manual(body.elenco or "", body.comune)
    try:
        radius = body.radius_km or get_settings(session).spont_radius_km
        result = find_companies(session, profile, radius, sector=body.sector, comune=body.comune)
    except MissingInput as exc:
        if not manual:
            raise HTTPException(422, str(exc)) from None
        result = None
    candidates = (result.candidates if result else []) + manual
    saved = save_companies(session, profile, candidates)
    return CompanyFindOut(companies=[_out(session, profile, c) for c in saved],
                   warnings=result.warnings if result else [],
                   attribution=result.attribution if result else "")


@router.get("/profiles/{profile_id}/companies", response_model=list[CompanyOut])
def list_companies(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[CompanyOut]:
    profile = get_owned_profile(session, user, profile_id)
    rows = session.exec(select(Company).where(Company.profile_id == profile.id).order_by(col(Company.created_at)))
    return [_out(session, profile, c) for c in rows]


@router.post("/profiles/{profile_id}/companies/reputation", response_model=list[CompanyOut])
def company_reputation(profile_id: uuid.UUID, body: CompanyReputationIn, session: SessionDep,
                       user: CurrentUser) -> list[CompanyOut]:
    profile = get_owned_profile(session, user, profile_id)
    companies = [c for i in body.company_ids if (c := session.get(Company, i)) and c.profile_id == profile.id]
    needed = 0
    for company in companies:
        if not company.domain:
            continue
        try:
            reputation(session, company.domain, confirmed=body.confirmed, profile_id=profile.id)
        except NeedsCostConfirmation as exc:
            needed += exc.estimate
    if needed:
        raise HTTPException(409, f"Valutare le recensioni costa circa {needed} token: confermi?")
    return [_out(session, profile, c) for c in companies]


class OutreachIn(BaseModel):
    company_ids: list[uuid.UUID]
    mode: Literal["B", "C"] = "B"


class ApproveIn(BaseModel):
    outreach_ids: list[uuid.UUID]


class ManualDoneIn(BaseModel):
    outcome: Literal["contattata", "non_interessata", "da_richiamare", "non_contattare"]


@router.post("/profiles/{profile_id}/outreach", response_model=list[Outreach])
def prepare_outreach(profile_id: uuid.UUID, body: OutreachIn, session: SessionDep, user: CurrentUser) -> list[Outreach]:
    """«Prepara selezionate»: lettera e CV per ogni azienda (B: bozze da approvare, C: in coda)."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        return enqueue(session, profile, body.company_ids, body.mode)
    except AllModelsFailed:  # senza AI niente lettere: errore chiaro, non un falso successo
        session.rollback()
        raise HTTPException(502, "AI non disponibile: collega un provider in Impostazioni › AI "
                                 "per preparare le lettere") from None


@router.get("/profiles/{profile_id}/outreach", response_model=list[Outreach])
def list_outreach(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Outreach]:
    profile = get_owned_profile(session, user, profile_id)
    return list(session.exec(select(Outreach).where(Outreach.profile_id == profile.id)
                             .order_by(col(Outreach.created_at).desc())))


@router.post("/profiles/{profile_id}/outreach/approve", response_model=list[Outreach])
def approve_outreach(profile_id: uuid.UUID, body: ApproveIn, session: SessionDep, user: CurrentUser) -> list[Outreach]:
    """«Invia selezionate» (modalità B): in coda con intervalli casuali e tetto giornaliero."""
    return approve(session, get_owned_profile(session, user, profile_id), body.outreach_ids)


class PreferredIn(BaseModel):
    """Un'azienda salvata (`company_id`) o un nome scritto a mano."""
    company_id: uuid.UUID | None = None
    name: str = Field(default="", max_length=300)


@router.get("/profiles/{profile_id}/companies/preferred", response_model=list[CompanyPreferred])
def list_preferred(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[CompanyPreferred]:
    return list_names(session, get_owned_profile(session, user, profile_id).id)


@router.post("/profiles/{profile_id}/companies/preferred", response_model=CompanyPreferred)
def add_preferred(profile_id: uuid.UUID, body: PreferredIn, session: SessionDep,
                  user: CurrentUser) -> CompanyPreferred:
    """«Aggiungi ai preferiti»: per queste aziende l'invio aspetta sempre la conferma."""
    profile = get_owned_profile(session, user, profile_id)
    company = session.get(Company, body.company_id) if body.company_id else None
    if body.company_id and (company is None or company.profile_id != profile.id):
        raise HTTPException(404, "Azienda non trovata")
    try:
        return add_name(session, profile, name=body.name, company=company)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@router.delete("/companies/preferred/{preferred_id}", response_model=Message)
def remove_preferred(preferred_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    row = session.get(CompanyPreferred, preferred_id)
    if row is None:
        raise HTTPException(404, "Azienda non trovata tra le preferite")
    get_owned_profile(session, user, row.profile_id)
    remove_name(session, row)
    return Message(message="Azienda tolta dalle preferite")


@router.post("/outreach/{outreach_id}/manual", response_model=Outreach)
def manual_outcome(outreach_id: uuid.UUID, body: ManualDoneIn, session: SessionDep, user: CurrentUser) -> Outreach:
    item = session.get(Outreach, outreach_id)
    if item is None:
        raise HTTPException(404, "Contatto non trovato")
    return manual_done(session, get_owned_profile(session, user, item.profile_id), outreach_id, body.outcome)


@router.post("/companies/{company_id}/contacts", response_model=list[CompanyContact])
def find_contacts(company_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[CompanyContact]:
    _, company = _owned_company(session, user, company_id)
    return company_contacts(session, company)


class EnsureIn(BaseModel):
    name: str


class NotesIn(BaseModel):
    notes: str = ""


@router.get("/profiles/{profile_id}/companies/overview", response_model=list[CompanyRow])
def companies_overview(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[CompanyRow]:
    """R10a: per azienda (nome normalizzato) annunci aperti, candidature, contatti, ultimo contatto, esclusione."""
    return overview(session, get_owned_profile(session, user, profile_id).id)


@router.post("/profiles/{profile_id}/companies/ensure", response_model=Company)
def ensure_company(profile_id: uuid.UUID, body: EnsureIn, session: SessionDep, user: CurrentUser) -> Company:
    """L'azienda con quel nome, creata se finora c'era solo come testo negli annunci (per note ed esclusione)."""
    profile = get_owned_profile(session, user, profile_id)
    if not body.name.strip() or not normalize_name(body.name):
        raise HTTPException(422, "Scrivi il nome dell'azienda")
    return find_or_create(session, profile.id, body.name)


@router.put("/companies/{company_id}/notes", response_model=Company)
def set_notes(company_id: uuid.UUID, body: NotesIn, session: SessionDep, user: CurrentUser) -> Company:
    _, company = _owned_company(session, user, company_id)
    company.notes = body.notes.strip()[:5000] or None
    session.add(company)
    session.commit()
    session.refresh(company)
    return company


@router.delete("/companies/{company_id}/block", response_model=Message)
def unblock_company(company_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    """«Riporta nelle ricerche»: toglie il blocco; già libera = niente da fare, non un errore."""
    _, company = _owned_company(session, user, company_id)
    unblock(session, company)
    return Message(message="Azienda di nuovo tra quelle proposte")


@router.post("/companies/{company_id}/block", response_model=Message)
def block_company(company_id: uuid.UUID, body: CompanyBlockIn, session: SessionDep, user: CurrentUser) -> Message:
    profile, company = _owned_company(session, user, company_id)
    block(session, profile, company, body.reason)
    return Message(message="Azienda bloccata: non verrà più proposta")
