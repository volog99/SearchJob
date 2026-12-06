"""GET /dashboard: una sola chiamata per la pagina, risposta validata sullo schema (spec Dashboard §5)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.dashboard.agenda import AgendaOut, agenda
from searchjob.dashboard.avvisi import AvvisiOut, avvisi
from searchjob.dashboard.menu import MenuCounts, menu_counts
from searchjob.dashboard.service import DashboardOut, dashboard
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardOut)
def read_dashboard(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
                   days: Annotated[int, Query(ge=0, le=3650, description="0 = tutto")] = 30,
                   pertinent_only: bool = False) -> DashboardOut:
    return dashboard(session, get_owned_profile(session, user, profile_id), days=days or None,
                     pertinent_only=pertinent_only, admin=user.is_superuser)


@router.get("/profiles/{profile_id}/menu-counts", response_model=MenuCounts)
def read_menu_counts(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> MenuCounts:
    """Numeri sulle voci del menu (annunci nuovi con voto da avviso)."""
    return menu_counts(session, get_owned_profile(session, user, profile_id))


@router.get("/profiles/{profile_id}/agenda", response_model=AgendaOut)
def read_agenda(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> AgendaOut:
    """«Prossimo impegno» e «Poi, in agenda» del Pannello: colloqui e scadenze dei prossimi 30 giorni."""
    return agenda(session, get_owned_profile(session, user, profile_id))


@router.get("/profiles/{profile_id}/avvisi", response_model=AvvisiOut)
def read_avvisi(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> AvvisiOut:
    """Centro «Avvisi»: «Da fare tu» calcolato più le notizie."""
    return avvisi(session, get_owned_profile(session, user, profile_id), admin=user.is_superuser)
