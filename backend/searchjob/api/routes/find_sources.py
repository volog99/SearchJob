"""Annunci → Fonti: «Trova fonti», recensioni, «Attiva selezionati», ripiego AI (spec Fonti intelligenti §3, §6)."""

import uuid
from dataclasses import asdict
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import col, select

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.api.routes.sources import _owned_source
from searchjob.catalog import user_sites
from searchjob.jobs.adapter_sources import activate_adapter, adapter_status
from searchjob.jobs.find_sources import (
    SearchUnavailable,
    activate,
    find_sites,
    site_domain,
)
from searchjob.jobs.models import Source, SourceReview
from searchjob.jobs.recipe_learn import NeedsCostConfirmation
from searchjob.jobs.reputation import reputation
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["sources"])
Kind = Literal["api_ufficiale", "endpoint_pubblico", "jsonld_ats", "layout", "solo_email", "adattatore"]


class SiteOut(BaseModel):
    domain: str
    name: str
    url: str
    kind: str
    reason: str
    pertinence: int | None
    score: int | None
    summary: str
    cost: int
    guide: str | None = None


class FindOut(BaseModel):
    sites: list[SiteOut]
    review_cost_estimate: int


class ReviewsIn(BaseModel):
    domains: list[str]
    confirmed: bool = False


class ReputationOut(BaseModel):
    domain: str
    score: int | None
    summary: str
    tones: dict[str, int]


class ActivateItem(BaseModel):
    domain: str
    kind: Kind
    adapter: str | None = None  # con kind «adattatore»: il lettore dedicato del sito (dall'elenco), verificato


class ActivateIn(BaseModel):
    items: list[ActivateItem]
    confirmed: bool = False


class ActivationOut(BaseModel):
    domain: str
    status: str
    source_id: uuid.UUID | None = None
    guide: str | None = None
    preview: list[dict[str, Any]] = []
    estimate: int | None = None
    reason: str = ""


class UserSiteOut(BaseModel):
    """Un sito dell'elenco dell'utente, con l'esito della classificazione e lo stato della fonte se c'è già."""
    id: str
    name: str
    address: str | None
    category: str
    outcome: str | None
    checked_on: str | None
    page: str | None = None  # sezione lavoro letta nella verifica, se non è la home: «Attiva selezionati» parte da lì
    reason: str | None = None  # motivo dell'esito, lo stesso del rapporto della classificazione
    adapter: str | None = None  # con l'esito «adattatore»: il lettore dedicato di jobs/sources/
    serve_js: bool = False  # la pagina statica è vuota: si riempie solo con JavaScript
    source_status: str | None = None


class FallbackIn(BaseModel):
    confirmed: bool


@router.post("/profiles/{profile_id}/sources/find", response_model=FindOut)
def find(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> FindOut:
    profile = get_owned_profile(session, user, profile_id)
    try:
        result = find_sites(session, profile)
    except SearchUnavailable as exc:
        raise HTTPException(502, str(exc)) from None
    return FindOut(sites=[SiteOut(**asdict(s)) for s in result.sites], review_cost_estimate=result.review_cost_estimate)


@router.post("/profiles/{profile_id}/sources/reviews", response_model=list[ReputationOut])
def reviews(profile_id: uuid.UUID, body: ReviewsIn, session: SessionDep, user: CurrentUser) -> list[ReputationOut]:
    get_owned_profile(session, user, profile_id)
    out, needed = [], 0
    for domain in body.domains[:20]:
        try:
            rep = reputation(session, domain, confirmed=body.confirmed, profile_id=profile_id)
        except NeedsCostConfirmation as exc:
            needed += exc.estimate
            continue
        out.append(ReputationOut(domain=domain, score=rep.score, summary=rep.summary, tones=rep.tones))
    if needed:
        raise HTTPException(409, f"Valutare le recensioni costa circa {needed} token: confermi?")
    return out


@router.get("/sources/reviews/{domain}", response_model=list[SourceReview])
def list_reviews(domain: str, session: SessionDep, _: CurrentUser) -> list[SourceReview]:
    rows = session.exec(select(SourceReview).where(SourceReview.domain == domain)
                        .order_by(col(SourceReview.published_at).desc())).all()
    return list(rows[:50])


@router.post("/profiles/{profile_id}/sources/activate", response_model=list[ActivationOut])
def activate_selected(profile_id: uuid.UUID, body: ActivateIn, session: SessionDep,
                      user: CurrentUser) -> list[ActivationOut]:
    profile = get_owned_profile(session, user, profile_id)
    done = []
    for item in body.items:  # nell'ordine scelto; un sito con un adattatore dedicato accende quella fonte
        if item.kind == "adattatore":
            done.append(activate_adapter(session, profile.id, item.domain, item.adapter))
        else:
            done += activate(session, profile, [(item.domain, item.kind)], confirmed=body.confirmed)
    return [ActivationOut(**asdict(a)) for a in done]


@router.get("/profiles/{profile_id}/sources/user-sites", response_model=list[UserSiteOut])
def list_user_sites(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[UserSiteOut]:
    """«Dal tuo elenco» (spec estrazione locale §3): sola lettura; si attiva con «Aggiungi a mano» e «Attiva»."""
    profile = get_owned_profile(session, user, profile_id)
    sources = list(session.exec(select(Source).where(Source.profile_id == profile.id)).all())
    in_use = {str(s.config["domain"]): s.status for s in sources if s.config.get("domain")}
    out = []
    for site in user_sites():
        address = site.address
        url = address if address is None or "://" in address else f"https://{address}/"
        status = in_use.get(site_domain(url)) if url else None
        if site.outcome == "adattatore":  # lo legge la fonte dell'adattatore, non una fonte del suo dominio
            status = adapter_status(sources, address, site.adapter)
        out.append(UserSiteOut(**asdict(site), source_status=status))
    return out


@router.post("/sources/{source_id}/fallback", response_model=Source)
def confirm_fallback(source_id: uuid.UUID, body: FallbackIn, session: SessionDep, user: CurrentUser) -> Source:
    """Conferma (o revoca) il ripiego con l'Estrattore AI per una fonte «da aggiornare»."""
    source = _owned_source(session, user, source_id)
    source.config = {**source.config, "ripiego_confermato": body.confirmed}
    session.add(source)
    session.commit()
    session.refresh(source)
    return source
