"""Confronto offerte e trattativa (spec Confronto offerte)."""

import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

from searchjob.ai.runner import AllModelsFailed, ConsentRequired
from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.api.routes.documents import MAX_UPLOAD
from searchjob.applications.models import Application
from searchjob.contacts import service as contacts_service
from searchjob.core.vault import VaultLocked
from searchjob.cv import FidelityError
from searchjob.documents.ingest import ingest_upload
from searchjob.offers import contract, market, negotiate, reference_pay, service
from searchjob.offers.models import OfferDetails
from searchjob.privacy import Consent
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


class ContractDocument(BaseModel):
    id: uuid.UUID
    name: str
    doc_type: str | None = None
    ready: bool  # testo letto: si può leggere come contratto
    note: str | None = None  # perché non è pronto (conferma da dare nell'archivio, testo illeggibile, errore)


class ContractIn(BaseModel):
    document_id: uuid.UUID
    consent: bool = False  # «Leggi con l'AI» nella finestra di conferma, per un documento nel dubbio


class ContractConsentAsk(BaseModel):
    detail: str
    ask: str
    provider: str


def _contract_doc(doc: Any) -> ContractDocument:
    ready = doc.status in contract.READY and bool((doc.text or "").strip())
    note = None if ready else doc.status_message or (
        "Nel documento non c'è testo leggibile" if doc.status in contract.READY else None)
    return ContractDocument(id=doc.id, name=doc.original_name, doc_type=doc.doc_type, ready=ready, note=note)


@router.get("/applications/{application_id}/offer/contract", response_model=contract.ContractReview | None)
def contract_reading(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Any:
    """Ultima lettura del contratto salvata, o null se non c'è ancora."""
    _, app = _app(session, user, application_id)
    return contract.stored(session, app)


@router.get("/applications/{application_id}/offer/contract/documents", response_model=list[ContractDocument])
def contract_documents(application_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[ContractDocument]:
    """Contratti e lettere d'offerta già nell'archivio (mai identità né documenti sanitari)."""
    profile, _ = _app(session, user, application_id)
    return [_contract_doc(d) for d in contract.choosable(session, profile.id)]


@router.post("/applications/{application_id}/offer/contract/file", response_model=ContractDocument)
def upload_contract(application_id: uuid.UUID, file: UploadFile, session: SessionDep,
                    user: CurrentUser) -> ContractDocument:
    """Carica il contratto: si legge il testo, ma il Lettore di documenti non lo analizza per la scheda."""
    # `def`, non `async def` (SE-4): database e file nel pool di thread
    profile, _ = _app(session, user, application_id)
    data = file.file.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "File troppo grande (massimo 25 MB)")
    try:
        doc = ingest_upload(session, profile, file.filename or "contratto", data, purpose=contract.PURPOSE)
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per caricare il contratto") from None
    return _contract_doc(doc)


@router.post("/applications/{application_id}/offer/contract", response_model=contract.ContractReview,
             responses={409: {"model": ContractConsentAsk}})
def read_contract(application_id: uuid.UUID, body: ContractIn, session: SessionDep, user: CurrentUser) -> Any:
    """Legge il documento scelto e lo confronta con le regole di legge (senza AI); l'esito resta salvato."""
    _, app = _app(session, user, application_id)
    consents = (Consent("identita", body.document_id),) if body.consent else ()
    try:
        return contract.review(session, app, body.document_id, consents=consents)
    except LookupError:  # mai il testo dell'eccezione: anche un KeyError è un LookupError (regola 165)
        raise HTTPException(404, "Documento non trovato") from None
    except contract.ContractRefused as exc:
        raise HTTPException(422, str(exc)) from None
    except contract.NotReady as exc:
        raise HTTPException(409, str(exc)) from None
    except ConsentRequired as exc:
        return JSONResponse(status_code=409, content=ContractConsentAsk(
            detail=f"Il documento si legge male e può essere un documento d'identità: per leggerlo con {exc.provider} "
                   "serve la tua conferma", ask=exc.ask, provider=exc.provider).model_dump())
    except AllModelsFailed:
        raise HTTPException(502, "AI non disponibile: riprova più tardi o leggi il contratto con un CAF") from None


@router.get("/applications/{application_id}/offer/reference", response_model=reference_pay.ReferenceOut)
def offer_reference(application_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                    group: str | None = Query(None, pattern="^OC[1-9]$")) -> reference_pay.ReferenceOut:
    """Media ufficiale Eurostat del gruppo della mansione: a parte, così non ferma il confronto di mercato."""
    _, app = _app(session, user, application_id)
    return reference_pay.for_offer(session, app, group)
