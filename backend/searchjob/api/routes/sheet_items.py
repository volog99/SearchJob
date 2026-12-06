"""Voci degli elenchi della scheda scritte a mano (spec 2026-11-10 §1): aggiunta, modifica, eliminazione.

Nessuna chiamata AI: si salva solo ciò che scrive l'utente. `before` è la voce come la vedeva il client.
"""

import uuid
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.profiles import Sheet, manual
from searchjob.profiles.models import Profile, get_owned_profile

router = APIRouter(tags=["profiles"])


class ItemIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    value: dict[str, Any]


class ItemEditIn(ItemIn):
    before: dict[str, Any]


class ItemRemoveIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    before: dict[str, Any]


def save(session: SessionDep, profile: Profile, change: Callable[[Sheet], Sheet]) -> dict[str, Any]:
    """Applica una modifica a mano alla scheda e la salva; gli errori di `manual` diventano 404/409/422.
    Risponde con la scheda salvata (JSON senza i valori vuoti): il tipo `Sheet` non va nel client, dove
    `Source` è già il nome delle fonti di annunci."""
    try:
        sheet = change(Sheet.model_validate(profile.sheet or {}))
    except manual.UnknownSection as exc:
        raise HTTPException(404, str(exc)) from None
    except manual.SheetChanged as exc:
        raise HTTPException(409, str(exc)) from None
    except manual.InvalidValue as exc:
        raise HTTPException(422, str(exc)) from None
    profile.sheet = sheet.model_dump(mode="json", exclude_none=True)
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return profile.sheet


@router.post("/profiles/{profile_id}/sheet/{section}/items", response_model=dict[str, Any])
def add_item(profile_id: uuid.UUID, section: str, body: ItemIn, session: SessionDep,
             user: CurrentUser) -> dict[str, Any]:
    profile = get_owned_profile(session, user, profile_id)
    return save(session, profile, lambda s: manual.add_item(s, section, body.value))


@router.put("/profiles/{profile_id}/sheet/{section}/items/{index}", response_model=dict[str, Any])
def update_item(profile_id: uuid.UUID, section: str, index: int, body: ItemEditIn, session: SessionDep,
                user: CurrentUser) -> dict[str, Any]:
    profile = get_owned_profile(session, user, profile_id)
    return save(session, profile, lambda s: manual.update_item(s, section, index, body.before, body.value))


@router.post("/profiles/{profile_id}/sheet/{section}/items/{index}/restore", response_model=dict[str, Any])
def restore_item(profile_id: uuid.UUID, section: str, index: int, body: ItemEditIn, session: SessionDep,
                 user: CurrentUser) -> dict[str, Any]:
    """«Annulla» di una modifica: `value` è la voce com'era (con provenienza), `before` quella appena salvata."""
    profile = get_owned_profile(session, user, profile_id)
    return save(session, profile, lambda s: manual.restore_item(s, section, index, body.before, body.value))


@router.post("/profiles/{profile_id}/sheet/{section}/items/{index}/remove", response_model=dict[str, Any])
def remove_item(profile_id: uuid.UUID, section: str, index: int, body: ItemRemoveIn, session: SessionDep,
                user: CurrentUser) -> dict[str, Any]:
    profile = get_owned_profile(session, user, profile_id)
    return save(session, profile, lambda s: manual.remove_item(s, section, index, body.before))
