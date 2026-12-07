"""Confronto offerte e trattativa (spec Confronto offerte)."""

import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.applications.models import Application
from searchjob.contacts import service as contacts_service
from searchjob.cv import FidelityError
from searchjob.offers import market, negotiate, reference_pay, service
from searchjob.offers.models import OfferDetails
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["offers"])
MAX_REPLY = 5000


class Benefit(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    valore_mese: float | None = Field(default=None, ge=0)


class OfferIn(BaseModel):
    ral: float | None = Field(default=None, ge=0)
    mensilita: int | None = Field(default=None, ge=12, le=16)
    contratto: str | None = Field(default=None, max_length=80)
    durata_mesi: int | None = Field(default=None, ge=0)
    prova_giorni: int | None = Field(default=None, ge=0)
    orario: str | None = Field(default=None, max_length=120)
    benefit: list[Benefit] | None = Field(default=None, max_length=20)
    scadenza_risposta: date | None = None
    bozza: str | None = None  # risposta all'azienda scritta dall'utente (o dall'AI e poi corretta)

    @field_validator("bozza")
    @classmethod
    def _short_draft(cls, value: str | None) -> str | None:
        if value is not None and len(value) > MAX_REPLY:
            raise PydanticCustomError("too_long", "Testo troppo lungo (massimo 5.000 caratteri)")
        return value


class DraftIn(BaseModel):
    cite_others: bool = False


class DraftOut(BaseModel):
    text: str


def _app(session: Any, user: Any, app_id: uuid.UUID, *, only_offers: bool = True) -> tuple[Any, Application]:
    app = session.get(Application, app_id)
    if app is None:
        raise HTTPException(404, "Candidatura non trovata")
    profile = get_owned_profile(session, user, app.profile_id)
    if only_offers and app.status != "offerta":
        raise HTTPException(409, "La candidatura non è in stato «offerta»")
    return profile, app


@router.get("/profiles/{profile_id}/offers/compare", response_model=service.Comparison)
def compare_offers(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                   ids: list[uuid.UUID] = Query(default=[])) -> service.Comparison:
    return _compare(profile_id, session, user, ids, compute=False)


@router.post("/profiles/{profile_id}/offers/compare", response_model=service.Comparison)
def compute_offer_commutes(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                           ids: list[uuid.UUID] = Query(default=[])) -> service.Comparison:
    """Lo stesso confronto, calcolando e salvando i tragitti che mancano."""
    return _compare(profile_id, session, user, ids, compute=True)


def _compare(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser, ids: list[uuid.UUID],
             *, compute: bool) -> service.Comparison:
    profile = get_owned_profile(session, user, profile_id)
    try:
        return service.compare(session, profile, ids, compute=compute)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None


@router.put("/applications/{application_id}/offer", response_model=OfferDetails)
def update_offer(application_id: uuid.UUID, body: OfferIn, session: SessionDep, user: CurrentUser) -> OfferDetails:
    _, app = _app(session, user, application_id)
    return service.update_offer(session, app, body.model_dump(mode="json", exclude_unset=True))


@router.post("/applications/{application_id}/offer/draft", response_model=DraftOut)
def draft_reply(application_id: uuid.UUID, body: DraftIn, session: SessionDep, user: CurrentUser) -> DraftOut:
    profile, app = _app(session, user, application_id)
    try:
        return DraftOut(text=negotiate.draft(session, profile, app.id, cite_others=body.cite_others))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except FidelityError:
        raise HTTPException(422, "La bozza non è fedele alla tua scheda: scrivi il testo a mano") from None
    except AllModelsFailed:
        raise HTTPException(502, "AI non disponibile: scrivi il testo a mano") from None


class OfferContact(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    phone: str | None = None


@router.get("/applications/{application_id}/offer/contacts", response_model=list[OfferContact])
def offer_contacts(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[OfferContact]:
    """Destinatari possibili per «Scrivi email»: contatti della rubrica legati alla candidatura o all'annuncio."""
    profile, app = _app(session, user, application_id, only_offers=False)  # serve anche a «Chi chiama» del colloquio
    found = contacts_service.for_application(session, profile.id, app.id, app.job_id)
    return [OfferContact(id=c.id, name=contacts_service.title(c), email=c.email or "", phone=c.phone)
            for c in found]


@router.get("/applications/{application_id}/offer/market", response_model=market.Market)
def offer_market(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> market.Market:
    """«Rispetto al mercato» (F32): stipendi degli annunci raccolti, stessa mansione, 30 km, 60 giorni."""
    _, app = _app(session, user, application_id)
    return market.for_offer(session, app)


@router.get("/applications/{application_id}/offer/reference", response_model=reference_pay.ReferenceOut)
def offer_reference(application_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                    group: str | None = Query(None, pattern="^OC[1-9]$")) -> reference_pay.ReferenceOut:
    """Media ufficiale Eurostat del gruppo della mansione: a parte, così non ferma il confronto di mercato."""
    _, app = _app(session, user, application_id)
    return reference_pay.for_offer(session, app, group)
