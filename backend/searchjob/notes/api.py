"""API degli Appunti (spec Appunti §4): GET/PUT con versione (409 con il testo attuale), cronologia."""

import uuid
from datetime import date, datetime

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from searchjob.api.deps import CurrentUser, SessionDep
from searchjob.notes.service import (
    MAX_CHARS,
    VersionConflict,
    get_note,
    restore,
    save,
    versions,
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
    day: date
    content: str


def _out(note) -> NoteOut:  # noqa: ANN001
    return NoteOut(content=note.content, version=note.version, updated_at=note.updated_at)


@router.get("/notes/{profile_id}", response_model=NoteOut)
def read_note(profile_id: uuid.UUID, session: SessionDep, user: CurrentUser) -> NoteOut:
    profile = get_owned_profile(session, user, profile_id)
    return _out(get_note(session, profile.id))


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
    return [NoteVersionOut(day=v.day, content=v.content) for v in versions(session, get_note(session, profile.id))]


@router.post("/notes/{profile_id}/versions/{day}/restore", response_model=NoteOut)
def restore_version(profile_id: uuid.UUID, day: date, session: SessionDep, user: CurrentUser) -> NoteOut:
    profile = get_owned_profile(session, user, profile_id)
    try:
        return _out(restore(session, get_note(session, profile.id), day))
    except LookupError:
        raise HTTPException(404, "Versione non trovata") from None
