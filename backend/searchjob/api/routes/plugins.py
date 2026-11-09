import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlmodel import col, select

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.deps import AdminUser, CurrentUser, SessionDep
from searchjob.plugins import install
from searchjob.plugins.commands import CommandError, run_command
from searchjob.plugins.models import Plugin
from searchjob.profiles.models import get_owned_profile

router = APIRouter(tags=["plugins"])


class PluginOut(BaseModel):
    id: uuid.UUID
    name: str
    version: str
    description: str
    author: str | None
    enabled: bool
    commands: list[dict[str, Any]]
    connectors: list[dict[str, Any]]
    installed_at: datetime


class EnabledIn(BaseModel):
    enabled: bool


class CommandIn(BaseModel):
    inputs: dict[str, Any] = {}


def _get(session: SessionDep, plugin_id: uuid.UUID) -> Plugin:
    plugin = session.get(Plugin, plugin_id)
    if plugin is None:
        raise HTTPException(404, "Plugin non trovato")
    return plugin


@router.get("/plugins", response_model=list[PluginOut])
def list_plugins(session: SessionDep, _user: CurrentUser) -> list[Plugin]:
    return list(session.exec(select(Plugin).order_by(col(Plugin.name))).all())


@router.post("/plugins", response_model=PluginOut)
def install_plugin(file: UploadFile, session: SessionDep, admin: AdminUser, replace: bool = False) -> Plugin:
    data = file.file.read(install.MAX_BYTES + 1)
    if len(data) > install.MAX_BYTES:
        raise HTTPException(422, "Plugin troppo grande (massimo 5 MB)")
    try:
        meta, files = install.read_plugin(data)
        existing = session.exec(select(Plugin).where(Plugin.name == meta["name"])).first()
        if existing and not replace:
            raise HTTPException(409, f"Il plugin «{meta['name']}» è già installato: scegli «Aggiorna»")
        install.write_plugin(meta["name"], files)
    except install.PluginError as exc:
        raise HTTPException(422, str(exc)) from None
    plugin = existing or Plugin(name=meta["name"], installed_by=admin.id, version=meta["version"])
    for key in ("version", "description", "author", "commands", "connectors"):
        setattr(plugin, key, meta[key])
    plugin.installed_by = admin.id
    session.add(plugin)
    session.commit()
    session.refresh(plugin)
    return plugin


@router.put("/plugins/{plugin_id}", response_model=PluginOut)
def set_enabled(plugin_id: uuid.UUID, body: EnabledIn, session: SessionDep, _admin: AdminUser) -> Plugin:
    plugin = _get(session, plugin_id)
    plugin.enabled = body.enabled
    session.add(plugin)
    session.commit()
    session.refresh(plugin)
    return plugin


@router.delete("/plugins/{plugin_id}", status_code=204)
def delete_plugin(plugin_id: uuid.UUID, session: SessionDep, _admin: AdminUser) -> Response:
    plugin = _get(session, plugin_id)
    install.remove_plugin(plugin.name)
    session.delete(plugin)
    session.commit()
    return Response(status_code=204)


@router.post("/profiles/{profile_id}/plugins/{plugin_id}/commands/{command_id}")
def run_plugin_command(profile_id: uuid.UUID, plugin_id: uuid.UUID, command_id: str, body: CommandIn,
                       session: SessionDep, user: CurrentUser) -> dict[str, Any]:
    profile = get_owned_profile(session, user, profile_id)
    try:
        return run_command(session, profile, _get(session, plugin_id), command_id, body.inputs)
    except CommandError as exc:
        raise HTTPException(409, str(exc)) from None
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from None
    except AllModelsFailed as exc:
        raise HTTPException(502, f"AI non disponibile: {exc}") from None
