import uuid
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import select

from searchjob.ai import runner
from searchjob.ai.models import AiSettings, ProviderConnection, RoleSetting
from searchjob.ai.providers.base import ProviderError
from searchjob.ai.recommend import Recommendation, recommend
from searchjob.ai.roles import list_roles, load_role
from searchjob.api.deps import AdminUser, CurrentUser, SessionDep
from searchjob.core.vault import VaultLocked, vault
from searchjob.models import Message

router = APIRouter(prefix="/ai", tags=["ai"])
Level = Literal["economico", "bilanciato", "qualita"]


class ConnectionIn(BaseModel):
    kind: Literal["api", "locale", "abbonamento"]
    provider: str
    label: str
    base_url: str | None = None
    api_key: str | None = None
    monthly_budget_eur: float | None = None


class VerifyOut(BaseModel):
    ok: bool
    models: list[str]
    error: str | None


class LevelIn(BaseModel):
    level: Level


class RoleSettingIn(BaseModel):
    mode: Literal["auto", "fisso"]
    connection_id: uuid.UUID | None = None
    model: str | None = None


class RoleOut(BaseModel):
    role: str
    description: str
    mode: str
    connection_id: uuid.UUID | None
    model: str | None
    recommendation: Recommendation


@router.get("/connections", response_model=list[ProviderConnection])
def list_connections(session: SessionDep, _: CurrentUser) -> list[ProviderConnection]:
    return list(session.exec(select(ProviderConnection)).all())


@router.post("/connections", response_model=ProviderConnection)
def create_connection(body: ConnectionIn, session: SessionDep, _: AdminUser) -> ProviderConnection:
    conn = ProviderConnection(**body.model_dump(exclude={"api_key"}))
    if body.api_key:
        conn.secret_name = f"api:{conn.id}"
        try:
            vault.put_secret(conn.secret_name, body.api_key)
        except VaultLocked:
            raise HTTPException(409, "Sblocca la cassaforte per salvare la chiave")
    session.add(conn)
    session.commit()
    session.refresh(conn)
    return conn


@router.delete("/connections/{conn_id}", response_model=Message)
def delete_connection(conn_id: uuid.UUID, session: SessionDep, _: AdminUser) -> Message:
    conn = session.get(ProviderConnection, conn_id)
    if conn is None:
        raise HTTPException(404, "Collegamento non trovato")
    if conn.secret_name:
        vault.delete_secret(conn.secret_name)
    session.delete(conn)
    session.commit()
    return Message(message="Collegamento eliminato")


@router.post("/connections/{conn_id}/verify", response_model=VerifyOut)
def verify_connection(conn_id: uuid.UUID, session: SessionDep, _: AdminUser) -> VerifyOut:
    conn = session.get(ProviderConnection, conn_id)
    if conn is None:
        raise HTTPException(404, "Collegamento non trovato")
    try:
        models = runner.provider_factory(conn).list_models()
    except (ProviderError, VaultLocked) as exc:
        return VerifyOut(ok=False, models=[], error=str(exc) or "Cassaforte bloccata")
    return VerifyOut(ok=True, models=models, error=None)


@router.get("/level", response_model=AiSettings)
def get_level(session: SessionDep, _: CurrentUser) -> AiSettings:
    return session.get(AiSettings, 1) or AiSettings()


@router.put("/level", response_model=AiSettings)
def set_level(body: LevelIn, session: SessionDep, _: AdminUser) -> AiSettings:
    row = session.get(AiSettings, 1) or AiSettings()
    row.level = body.level
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/roles", response_model=list[RoleOut])
def list_role_settings(session: SessionDep, _: CurrentUser) -> list[RoleOut]:
    conns = list(session.exec(select(ProviderConnection)).all())
    available = [m for c in conns for m in runner.catalog_for(c)]
    level = (session.get(AiSettings, 1) or AiSettings()).level
    out = []
    for name in list_roles(runner.ROLES_DIR):
        spec = load_role(name, runner.ROLES_DIR)
        setting = session.get(RoleSetting, name) or RoleSetting(role=name)
        out.append(RoleOut(role=name, description=spec.description, mode=setting.mode,
                           connection_id=setting.connection_id, model=setting.model,
                           recommendation=recommend(spec.requirements, available, level)))  # type: ignore[arg-type]
    return out


@router.put("/roles/{role}", response_model=RoleSetting)
def set_role(role: str, body: RoleSettingIn, session: SessionDep, _: AdminUser) -> RoleSetting:
    row = session.get(RoleSetting, role) or RoleSetting(role=role)
    row.mode, row.connection_id, row.model = body.mode, body.connection_id, body.model
    session.add(row)
    session.commit()
    session.refresh(row)
    return row
