import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlmodel import select

from searchjob import monitor
from searchjob.ai import (
    first_choice,
    first_choice_view,
    preferred,
    reserve,
    runner,
    subscription,
)
from searchjob.ai.catalog import load_catalog
from searchjob.ai.keycheck import models_for_check, offers_for
from searchjob.ai.models import AiSettings, ProviderConnection, RoleSetting
from searchjob.ai.providers.base import ProviderError
from searchjob.ai.recommend import Recommendation, RoleRequirements, recommend
from searchjob.ai.role_status import role_warnings
from searchjob.ai.roles import list_roles, ordered_roles
from searchjob.api.deps import AdminUser, CurrentUser, SessionDep
from searchjob.core import keys
from searchjob.core.keys_models import KeyCheck, KeyStatus
from searchjob.core.vault import VaultLocked, vault
from searchjob.models import Message
from searchjob.monitor import CheckEvent
from searchjob.settings.ai_spend import SpendOut, ai_spend
from searchjob.settings.keys import save_check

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
    fallback: reserve.Fallback | None = None  # None = resta la riserva scelta prima


class RoleReserveOut(BaseModel):
    model: str
    reason: str
    since: datetime | None


class RoleOut(BaseModel):
    role: str
    label: str
    group: str
    description: str
    requirements: RoleRequirements
    mode: str
    connection_id: uuid.UUID | None
    model: str | None
    fallback: str
    warnings: list[str]
    in_reserve: RoleReserveOut | None
    recommendation: Recommendation


@router.get("/connections", response_model=list[ProviderConnection])
def list_connections(session: SessionDep, user: CurrentUser) -> list[ProviderConnection]:
    """L'abbonamento compare solo al suo proprietario (uso personale)."""
    return [c for c in session.exec(select(ProviderConnection)).all() if subscription.allowed(c, user.id)]


@router.post("/connections", response_model=ProviderConnection)
def create_connection(body: ConnectionIn, session: SessionDep, admin: AdminUser) -> ProviderConnection:
    conn = ProviderConnection(**body.model_dump(exclude={"api_key"}))
    try:
        subscription.claim(conn, admin.id)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    if body.api_key and not subscription.is_subscription(conn):  # abbonamento: nessuna credenziale salvata
        conn.secret_name = keys.ai_secret_name(conn.id)
        try:
            vault.put_secret(conn.secret_name, body.api_key)
        except VaultLocked:
            raise HTTPException(409, "Sblocca la cassaforte per salvare la chiave")
    session.add(conn)
    session.commit()
    session.refresh(conn)
    return conn


@router.delete("/connections/{conn_id}", response_model=Message)
def delete_connection(conn_id: uuid.UUID, session: SessionDep, admin: AdminUser) -> Message:
    conn = session.get(ProviderConnection, conn_id)
    if conn is None or not subscription.allowed(conn, admin.id):  # l'abbonamento di un altro admin non si tocca
        raise HTTPException(404, "Collegamento non trovato")
    if conn.secret_name:
        vault.delete_secret(conn.secret_name)
    status = session.get(KeyStatus, str(conn.id))
    if status:
        session.delete(status)
    session.delete(conn)
    session.commit()
    return Message(message="Collegamento eliminato")


@router.post("/connections/{conn_id}/verify", response_model=VerifyOut)
def verify_connection(conn_id: uuid.UUID, session: SessionDep, admin: AdminUser) -> VerifyOut:
    conn = session.get(ProviderConnection, conn_id)
    if conn is None or not subscription.allowed(conn, admin.id):
        raise HTTPException(404, "Collegamento non trovato")
    try:
        with monitor.track(CheckEvent, provider=conn.provider):
            models = models_for_check(runner.provider_factory(conn))
    except (ProviderError, VaultLocked) as exc:
        return VerifyOut(ok=False, models=[], error=str(exc) or "Cassaforte bloccata")
    reserve.clear_for_connection(session, conn.id)  # chiave di nuovo valida: i ruoli tornano al modello scelto
    save_check(session, conn.id, KeyCheck(ok=True, offers=offers_for(models)))  # l'elenco resta salvato (§6.4)
    return VerifyOut(ok=True, models=models, error=None)


@router.get("/spend", response_model=SpendOut)
def read_spend(session: SessionDep, user: CurrentUser) -> SpendOut:
    """Spesa AI del mese per provider, con il tetto: la barra di stato e il Pannello (F54)."""
    return ai_spend(session, visible=lambda conn: subscription.allowed(conn, user.id))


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


def _warnings(session: SessionDep, setting: RoleSetting, req: RoleRequirements, rec: Recommendation) -> list[str]:
    if setting.mode != "fisso" or not setting.model:
        return []
    if setting.connection_id is None or session.get(ProviderConnection, setting.connection_id) is None:
        return ["La chiave scelta non c'è più: il ruolo usa il modello consigliato"]
    chosen = next((m for m in load_catalog() if m.id == setting.model), None)
    return role_warnings(req, chosen, setting.model, rec.best)


@router.get("/roles", response_model=list[RoleOut])
def list_role_settings(session: SessionDep, user: CurrentUser) -> list[RoleOut]:
    conns = [c for c in session.exec(select(ProviderConnection)).all() if subscription.allowed(c, user.id)]
    available = [m for c in conns for m in runner.catalog_for(c)]
    level = (session.get(AiSettings, 1) or AiSettings()).level
    out = []
    for spec in ordered_roles(runner.ROLES_DIR):
        setting = session.get(RoleSetting, spec.name) or RoleSetting(role=spec.name)
        rec = recommend(spec.requirements, [m for m in available if m.serves(spec.name)],
                        spec.requirements.level or level)  # type: ignore[arg-type]
        rec = preferred.prefer(spec.name, rec, bool(preferred.connections(session, spec.name, conns)))
        in_reserve = (RoleReserveOut(model=setting.reserve_model, reason=setting.reserve_reason or "",
                                     since=setting.reserve_since) if setting.reserve_model else None)
        out.append(RoleOut(role=spec.name, label=spec.label, group=spec.group, description=spec.description,
                           requirements=spec.requirements, mode=setting.mode, connection_id=setting.connection_id,
                           model=setting.model, fallback=reserve.fallback_of(setting),
                           warnings=_warnings(session, setting, spec.requirements, rec), in_reserve=in_reserve,
                           recommendation=rec))
    return out


def _local(session: SessionDep, conn_id: uuid.UUID | None) -> bool:
    conn = session.get(ProviderConnection, conn_id) if conn_id else None
    return conn is not None and runner.is_local(conn)


@router.get("/first-choice", response_model=list[first_choice_view.FirstChoiceOut])
def get_first_choice(session: SessionDep, user: CurrentUser) -> list[first_choice_view.FirstChoiceOut]:
    """Con quale AI leggere foto e siti (spec Provider AI liberi §6): vuota per chi non è amministratore."""
    return first_choice_view.entries(session, user)


@router.put("/roles/{role}", response_model=RoleSetting)
def set_role(role: str, body: RoleSettingIn, session: SessionDep, _: AdminUser) -> RoleSetting:
    if role not in list_roles(runner.ROLES_DIR):
        raise HTTPException(404, "Ruolo non trovato")
    if body.connection_id is not None and session.get(ProviderConnection, body.connection_id) is None:
        raise HTTPException(422, "Collegamento AI non trovato")
    if body.mode == "fisso" and not (body.model or "").strip():
        raise HTTPException(422, "Scegli il modello da usare per questo ruolo")
    row = session.get(RoleSetting, role) or RoleSetting(role=role)
    freed = role in first_choice.FREED_ROLES and body.mode == "fisso"
    was_local = row.mode == "fisso" and _local(session, row.connection_id)
    row.mode, row.connection_id, row.model = body.mode, body.connection_id, body.model
    first_choice.mark_chosen(row)  # scelta iniziale fatta (spec Provider AI liberi §6)
    if body.fallback:
        row.fallback = body.fallback
    elif freed and _local(session, body.connection_id):
        row.fallback = "solo_locali"  # scelta «sul PC»: la riserva non la tradisce passando al cloud
    elif freed and was_local:  # dal PC al cloud: il «solo locali» messo sopra non resta attaccato
        row.fallback = reserve.DEFAULT
    elif body.mode == "auto":  # «Torna al consigliato»: anche la riserva torna quella predefinita
        row.fallback = reserve.DEFAULT
    reserve.clear(row)  # scelta nuova: la riserva si ricalcola alla prossima chiamata
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.post("/roles/reset", response_model=Message)
def reset_roles(session: SessionDep, _: AdminUser) -> Message:
    """«Tutti al consigliato»: ogni ruolo torna su «Automatico» con la riserva predefinita."""
    for row in session.exec(select(RoleSetting)).all():
        before = first_choice.choice_of(row)
        row.mode, row.connection_id, row.model, row.fallback = "auto", None, None, reserve.DEFAULT
        first_choice.forget_if_changed(row, before)
        reserve.clear(row)
        session.add(row)
    session.commit()
    return Message(message="Tutti i ruoli usano il modello consigliato")
