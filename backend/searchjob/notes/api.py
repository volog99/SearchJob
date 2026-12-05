"""API degli Appunti (spec Appunti §4): GET/PUT con versione (409 con il testo attuale), cronologia."""

import uuid
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.models import Message
from searchjob.notes.models import Note, NoteLink
from searchjob.notes.service import (
    MAX_CHARS,
    LinkView,
    VersionConflict,
    all_links,
    get_note,
    link,
    links_for,
    peek_note,
    restore,
    save,
    targets,
    versions,
    view,
)
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["notes"])


class NoteOut(BaseModel):
    content: str
    version: int
    updated_at: datetime | None


class NoteIn(BaseModel):
    content: str = Field(max_length=MAX_CHARS)
    version: int


class NoteConflictOut(BaseModel):
    detail: str
    current: dict


class NoteVersionOut(BaseModel):
    id: uuid.UUID
    day: date
    kind: str
    created_at: datetime
    content: str


def _out(note) -> NoteOut:  # noqa: ANN001
    return NoteOut(content=note.content, version=note.version, updated_at=note.updated_at)


@router.get("/notes/{profile_id}", response_model=NoteOut)
def read_note(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> NoteOut:
    profile = get_owned_profile(session, user, profile_id)
    return _out(peek_note(session, profile.id))


@router.put("/notes/{profile_id}", response_model=NoteOut, responses={409: {"model": NoteConflictOut}})
def save_note(profile_id: uuid.UUID, body: NoteIn, session: SessionDep, user: CurrentUser):  # noqa: ANN201
    profile = get_owned_profile(session, user, profile_id)
    try:
        return _out(save(session, profile.id, body.content, body.version))
    except VersionConflict as exc:
        return JSONResponse(status_code=409, content={
            "detail": "Il foglio è stato modificato in un'altra scheda: ricaricato il testo aggiornato",
            "current": {"content": exc.current.content, "version": exc.current.version}})


@router.get("/notes/{profile_id}/versions", response_model=list[NoteVersionOut])
def list_versions(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> list[NoteVersionOut]:
    profile = get_owned_profile(session, user, profile_id)
    return [NoteVersionOut(id=v.id, day=v.day, kind=v.kind, created_at=v.created_at, content=v.content)
            for v in versions(session, peek_note(session, profile.id))]


@router.post("/notes/{profile_id}/versions/{version_id}/restore", response_model=NoteOut)
def restore_version(profile_id: uuid.UUID, version_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> NoteOut:
    profile = get_owned_profile(session, user, profile_id)
    try:
        return _out(restore(session, get_note(session, profile.id), version_id))
    except LookupError:
        raise HTTPException(404, "Versione non trovata") from None


class NoteLinkIn(BaseModel):
    target_kind: Literal["job", "application", "contact"]
    target_id: uuid.UUID
    snippet: str = Field(min_length=1, max_length=2000)
    anchor: int = 0


class NoteTarget(BaseModel):
    kind: str
    id: uuid.UUID
    label: str


@router.post("/notes/{profile_id}/links", response_model=LinkView)
def create_link(profile_id: uuid.UUID, body: NoteLinkIn, session: SessionDep, user: CurrentUser) -> LinkView:
    profile = get_owned_profile(session, user, profile_id)
    note = get_note(session, profile.id)
    try:
        row = link(session, note, body.target_kind, body.target_id, body.snippet, body.anchor)
    except LookupError:
        raise HTTPException(404, "Annuncio, candidatura o contatto non trovato") from None
    return view(note, row)


@router.get("/notes/{profile_id}/links", response_model=list[LinkView])
def read_links(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser,
               kind: Literal["job", "application", "contact"] | None = None,
               target_id: uuid.UUID | None = None) -> list[LinkView]:
    """Senza filtri: tutti i collegamenti del foglio; con `kind` e `target_id`: quelli di una scheda."""
    profile = get_owned_profile(session, user, profile_id)
    if kind and target_id:
        return links_for(session, profile.id, kind, target_id)
    return all_links(session, profile.id)


@router.delete("/notes/links/{link_id}", response_model=Message)
def delete_link(link_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> Message:
    row = session.get(NoteLink, link_id)
    note = session.get(Note, row.note_id) if row else None
    if row is None or note is None:
        raise HTTPException(404, "Collegamento non trovato")
    try:
        get_owned_profile(session, user, note.profile_id)
    except HTTPException:
        raise HTTPException(404, "Collegamento non trovato") from None
    session.delete(row)
    session.commit()
    return Message(message="Collegamento eliminato")


@router.get("/notes/{profile_id}/targets", response_model=list[NoteTarget])
def search_targets(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser, q: str = "") -> list[NoteTarget]:
    profile = get_owned_profile(session, user, profile_id)
    return [NoteTarget(**t) for t in targets(session, profile.id, q)]
