"""Configurazioni con nome dei ruoli AI (spec Selezione rapida §7.3): solo amministratore, ognuno vede le proprie."""

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from searchjob.ai import configs, runner
from searchjob.ai.models import RoleConfig
from searchjob.ai.roles import ordered_roles
from searchjob.api.deps import AdminUser, SessionDep
from searchjob.models import Message

router = APIRouter(prefix="/ai", tags=["ai"])


class RoleConfigOut(BaseModel):
    id: uuid.UUID
    name: str
    level: str
    choices: dict[str, Any]
    active: bool
    builtin: bool
    modified: bool
    updated_at: datetime


class RoleConfigIn(BaseModel):
    name: str | None = None


class RoleConfigPatch(BaseModel):
    name: str | None = None
    update_from_current: bool = False


class RoleConfigActivateOut(BaseModel):
    config: RoleConfigOut
    warnings: list[str]


def _out(session: Session, cfg: RoleConfig) -> RoleConfigOut:
    return RoleConfigOut(id=cfg.id, name=cfg.name, level=cfg.level, choices=cfg.choices or {}, active=cfg.active,
                         builtin=cfg.builtin, modified=configs.is_modified(session, cfg), updated_at=cfg.updated_at)


def _own(session: Session, config_id: uuid.UUID, user_id: uuid.UUID) -> RoleConfig:
    configs.ensure_builtin(session, user_id)  # l'elenco la mostra anche prima che sia salvata
    cfg = session.get(RoleConfig, config_id)
    if cfg is None or cfg.owner_id != user_id:
        raise HTTPException(404, "Configurazione non trovata")
    return cfg


def _not_builtin(cfg: RoleConfig) -> None:
    if cfg.builtin:
        raise HTTPException(409, f"La configurazione «{cfg.name}» è sempre disponibile: non si modifica né si elimina")


@router.get("/configs", response_model=list[RoleConfigOut])
def list_role_configs(session: SessionDep, user: AdminUser) -> list[RoleConfigOut]:
    return [_out(session, c) for c in configs.list_configs(session, user.id)]


@router.post("/configs", response_model=RoleConfigOut)
def create_role_config(body: RoleConfigIn, session: SessionDep, user: AdminUser) -> RoleConfigOut:
    configs.ensure_builtin(session, user.id)
    return _out(session, configs.save_current(session, user.id, body.name))


@router.patch("/configs/{config_id}", response_model=RoleConfigOut)
def update_role_config(config_id: uuid.UUID, body: RoleConfigPatch, session: SessionDep,
                       user: AdminUser) -> RoleConfigOut:
    cfg = _own(session, config_id, user.id)
    _not_builtin(cfg)
    configs.rename(session, cfg, body.name)
    if body.update_from_current:
        configs.update_from_current(session, cfg)
    return _out(session, configs.touch(session, cfg))


@router.delete("/configs/{config_id}", response_model=Message)
def delete_role_config(config_id: uuid.UUID, session: SessionDep, user: AdminUser) -> Message:
    cfg = _own(session, config_id, user.id)
    _not_builtin(cfg)
    session.delete(cfg)
    session.commit()
    return Message(message="Configurazione eliminata")


@router.post("/configs/{config_id}/activate", response_model=RoleConfigActivateOut)
def activate_role_config(config_id: uuid.UUID, session: SessionDep, user: AdminUser) -> RoleConfigActivateOut:
    cfg = _own(session, config_id, user.id)
    labels = {spec.name: spec.label for spec in ordered_roles(runner.ROLES_DIR)}
    warnings = configs.activate(session, cfg, labels)
    return RoleConfigActivateOut(config=_out(session, cfg), warnings=warnings)
