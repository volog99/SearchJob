"""Feed ICS in abbonamento, servito in locale (spec funzioni prima del collaudo §2.6, scelta 4a).

`GET /calendar/{token}/searchjob.ics` è senza accesso: la chiave è il token del profilo (256 bit casuali, nel
database solo l'impronta). Le altre rotte sono del proprietario del profilo: stato, crea o rigenera, spegni, e
«Scarica tutto in .ics» per le app che non arrivano a questo PC (nuovo Outlook, Google, telefono)."""

import uuid

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.applications import calendar_token
from searchjob.applications.calendar_feed import deadline_ics, feed
from searchjob.core.config import settings
from searchjob.models import Message
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["calendar"])

_MEDIA = "text/calendar; charset=utf-8"


class CalendarFeedOut(BaseModel):
    active: bool
    path: str | None = None  # solo dopo «Crea» o «Rigenera»: il token in chiaro non si salva e non si rilegge


def _base(request: Request) -> str:
    """L'indirizzo dell'app così come la raggiunge chi chiede (il server serve anche l'interfaccia): i link degli
    eventi aprono la pagina giusta; `FRONTEND_HOST` (:5173 di serie) su Windows sarebbe una pagina morta."""
    return str(request.base_url).rstrip("/")


def _path(token: str) -> str:
    return f"{settings.API_V1_STR}/calendar/{token}/searchjob.ics"


@router.get("/calendar/{token}/searchjob.ics", include_in_schema=False)
def subscribed_feed(token: str, session: SessionDep, request: Request) -> Response:
    profile = calendar_token.profile_for(session, token)
    if profile is None:
        raise HTTPException(404, "Calendario non trovato")
    return Response(feed(session, profile, base=_base(request)), media_type=_MEDIA,
                    headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
                             "Content-Disposition": "inline; filename=searchjob.ics"})


@router.get("/profiles/{profile_id}/calendar-feed", response_model=CalendarFeedOut)
def feed_status(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> CalendarFeedOut:
    profile = get_owned_profile(session, user, profile_id)
    return CalendarFeedOut(active=calendar_token.active(session, profile.id))


@router.post("/profiles/{profile_id}/calendar-feed", response_model=CalendarFeedOut)
def feed_create(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> CalendarFeedOut:
    """Crea il feed o lo rigenera: il vecchio indirizzo smette di funzionare."""
    profile = get_owned_profile(session, user, profile_id)
    return CalendarFeedOut(active=True, path=_path(calendar_token.issue(session, profile.id)))


@router.delete("/profiles/{profile_id}/calendar-feed", response_model=Message)
def feed_off(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    profile = get_owned_profile(session, user, profile_id)
    calendar_token.revoke(session, profile.id)
    return Message(message="Calendario in abbonamento spento")


@router.get("/profiles/{profile_id}/calendar.ics")
def feed_download(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser, request: Request) -> Response:
    profile = get_owned_profile(session, user, profile_id)
    return Response(feed(session, profile, base=_base(request)), media_type=_MEDIA,
                    headers={"Content-Disposition": "attachment; filename=SearchJob_calendario.ics"})


@router.get("/profiles/{profile_id}/jobs/{job_id}/scadenza.ics")
def deadline_download(profile_id: uuid.UUID, job_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                      request: Request) -> Response:
    """«Aggiungi al calendario» di un concorso o annuncio: la sua scadenza, con lo stesso UID del feed."""
    profile = get_owned_profile(session, user, profile_id)
    try:
        text = deadline_ics(session, profile, job_id, base=_base(request))
    except LookupError:
        raise HTTPException(404, "Annuncio non trovato") from None
    if text is None:
        raise HTTPException(422, "L'annuncio non ha una scadenza scritta: non c'è una data da aggiungere")
    return Response(text, media_type=_MEDIA, headers={"Content-Disposition": "attachment; filename=Scadenza.ics"})
