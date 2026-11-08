import uuid
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from searchjob.api.deps import AdminUser, CurrentUser, SessionDep
from searchjob.core import tasks
from searchjob.core.vault import VaultLocked, vault
from searchjob.jobs import discovery
from searchjob.jobs.models import Source
from searchjob.jobs.sources import ensure_default_sources
from searchjob.jobs.sources.base import SourceKind
from searchjob.models import Message
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["sources"])


class SourceIn(BaseModel):
    kind: SourceKind
    name: str = ""
    config: dict[str, Any] = {}


class SourceStatusIn(BaseModel):
    status: Literal["attiva", "disattiva"]


def _owned_source(session: Session, user: Any, source_id: uuid.UUID) -> Source:
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "Fonte non trovata")
    get_owned_profile(session, user, source.profile_id)
    return source


@router.get("/profiles/{profile_id}/sources", response_model=list[Source])
def list_sources(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[Source]:
    profile = get_owned_profile(session, user, profile_id)
    return ensure_default_sources(session, profile.id)


@router.post("/profiles/{profile_id}/sources", response_model=Source)
def add_source(profile_id: uuid.UUID, body: SourceIn, session: SessionDep, user: CurrentUser) -> Source:
    profile = get_owned_profile(session, user, profile_id)
    source = Source(profile_id=profile.id, kind=body.kind, name=body.name, config=body.config)
    session.add(source)
    session.commit()
    session.refresh(source)
    return source


@router.patch("/sources/{source_id}", response_model=Source)
def set_source_status(source_id: uuid.UUID, body: SourceStatusIn, session: SessionDep,
                      user: CurrentUser) -> Source:
    source = _owned_source(session, user, source_id)
    source.status, source.last_error = body.status, None
    session.add(source)
    session.commit()
    session.refresh(source)
    return source


@router.delete("/sources/{source_id}", response_model=Message)
def delete_source(source_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    session.delete(_owned_source(session, user, source_id))
    session.commit()
    return Message(message="Fonte eliminata")


class SourceKeysIn(BaseModel):
    """`None` lascia la chiave com'è, una stringa vuota la cancella."""
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    jooble_key: str | None = None
    tavily_key: str | None = None


def _keys_status() -> dict[str, bool]:
    return {name: vault.has_secret(f"api:{name}") for name in ("adzuna", "jooble", "tavily")}


def _store(name: str, value: str | None) -> None:
    if value is None:
        return
    if value:
        vault.put_secret(name, value)
    else:
        vault.delete_secret(name)


@router.get("/settings/sources/keys")
def get_source_keys(_: CurrentUser) -> dict[str, bool]:
    return _keys_status()


@router.put("/settings/sources/keys")
def put_source_keys(body: SourceKeysIn, _: AdminUser) -> dict[str, bool]:
    try:
        if body.adzuna_app_id is not None or body.adzuna_app_key is not None:
            both = (body.adzuna_app_id or "").strip(), (body.adzuna_app_key or "").strip()
            _store("api:adzuna", f"{both[0]}:{both[1]}" if all(both) else "")
        for name, value in (("jooble", body.jooble_key), ("tavily", body.tavily_key)):
            _store(f"api:{name}", None if value is None else value.strip())
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per salvare le chiavi") from None
    return _keys_status()


@router.post("/profiles/{profile_id}/sources/discover", response_model=tasks.Task)
def discover_sources(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> tasks.Task:
    """Cerca nuove fonti sul web; quelle trovate restano «proposta» finché non le attivi."""
    profile = get_owned_profile(session, user, profile_id)
    return discovery.submit_discovery(session, profile.id)
