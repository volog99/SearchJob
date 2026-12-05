"""Chiavi API in un solo posto (spec Selezione rapida §6): elenco, aggiunta, verifica, saldo e uso. Solo admin."""

import hashlib
import json
import time
import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from searchjob.ai import keycheck as ai_keycheck
from searchjob.ai import subscription
from searchjob.ai.models import AiSettings, ProviderConnection
from searchjob.api.deps import AdminUser, SessionDep
from searchjob.catalog.files import load_yaml
from searchjob.core import keys
from searchjob.core.keys_models import KeyCheck, KeyStatus, ServiceKey
from searchjob.core.vault import VaultLocked, vault
from searchjob.jobs import keycheck as svc_keycheck
from searchjob.models import Message
from searchjob.settings import keys as overview_mod
from searchjob.settings import keys_daily as _keys_daily  # noqa: F401  (registra il controllo giornaliero)
from searchjob.settings.keys import KeyOut

router = APIRouter(prefix="/keys", tags=["keys"])

VERIFY_EVERY_S = 10.0  # una verifica ogni 10 secondi per servizio (o chiave salvata)
LOCKED = "Sblocca la cassaforte per salvare la chiave"
_last_verify: dict[str, float] = {}
_pending: dict[str, KeyCheck] = {}  # esito dell'ultima «Verifica» non salvata, per impronta dei valori


class KeyVerifyIn(BaseModel):
    service: str
    values: dict[str, str] = Field(default_factory=dict)
    base_url: str | None = None


class KeyCreateIn(KeyVerifyIn):
    label: str | None = None


class KeyPatchIn(BaseModel):
    """Campi assenti = invariati; `null` cancella (credito, budget, soglia)."""

    label: str | None = None
    first: bool = False  # «Usa per prima»
    credit_loaded_eur: float | None = Field(default=None, ge=0)
    monthly_budget_eur: float | None = Field(default=None, ge=0)
    alert_below: float | None = Field(default=None, ge=0)


def _is_ai(service: str) -> bool:
    return service in load_yaml("providers.yaml")


def _fingerprint(body: KeyVerifyIn) -> str:
    raw = json.dumps([body.service, sorted(body.values.items()), body.base_url or ""])
    return hashlib.sha256(raw.encode()).hexdigest()


def _throttle(slot: str) -> None:
    now = time.monotonic()
    if now - _last_verify.get(slot, -VERIFY_EVERY_S) < VERIFY_EVERY_S:
        raise HTTPException(429, "Aspetta qualche secondo prima di verificare di nuovo")
    _last_verify[slot] = now


def _draft_conn(body: KeyVerifyIn, user_id: uuid.UUID) -> ProviderConnection:
    meta = load_yaml("providers.yaml").get(body.service) or {}
    conn = ProviderConnection(kind=meta.get("tipo") or "api", provider=body.service,
                              label=meta.get("nome") or body.service, base_url=(body.base_url or "").strip() or None)
    try:
        subscription.claim(conn, user_id)  # abbonamento: solo per l'amministratore che lo attiva
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    return conn


def _check(body: KeyVerifyIn, user_id: uuid.UUID) -> KeyCheck:
    if _is_ai(body.service):
        conn = _draft_conn(body, user_id)
        key = None if subscription.is_subscription(conn) else (body.values.get("api_key") or "").strip() or None
        return ai_keycheck.check_ai(conn, key)
    return svc_keycheck.check_service(body.service, body.values)


def _find(session: Session, key_id: uuid.UUID, user_id: uuid.UUID) -> ProviderConnection | ServiceKey:
    found = session.get(ProviderConnection, key_id) or session.get(ServiceKey, key_id)
    if found is None or (isinstance(found, ProviderConnection) and not subscription.allowed(found, user_id)):
        raise HTTPException(404, "Chiave non trovata")
    return found


def _one(session: Session, key_id: uuid.UUID, user_id: uuid.UUID) -> KeyOut:
    return next(k for k in overview_mod.overview(session, viewer=user_id) if k.id == key_id)


@router.get("", response_model=list[KeyOut])
def list_keys(session: SessionDep, admin: AdminUser) -> list[KeyOut]:
    return overview_mod.overview(session, viewer=admin.id)


@router.post("/verify", response_model=KeyCheck)
def verify_new_key(body: KeyVerifyIn, session: SessionDep, admin: AdminUser) -> KeyCheck:
    """Verifica senza salvare: l'esito resta in memoria e si salva con la chiave."""
    if not _is_ai(body.service) and body.service not in keys.services():
        raise HTTPException(422, "Servizio sconosciuto")
    _throttle(f"nuova:{body.service}")
    result = _check(body, admin.id)
    if _is_ai(body.service) and result.ok:
        level = (session.get(AiSettings, 1) or AiSettings()).level
        result.would_use = ai_keycheck.would_use([o["id"] for o in result.offers], level, body.service)
    _pending[_fingerprint(body)] = result
    return result


@router.post("", response_model=KeyOut)
def create_key(body: KeyCreateIn, session: SessionDep, admin: AdminUser) -> KeyOut:
    try:
        if _is_ai(body.service):
            conn = _draft_conn(body, admin.id)
            labels = {c.label for c in session.exec(select(ProviderConnection)).all()}
            conn.label = (body.label or "").strip() or keys.DEFAULT_LABEL
            n = 2
            base = conn.label
            while conn.label in labels:
                conn.label, n = f"{base} {n}", n + 1
            secret = (body.values.get("api_key") or "").strip()
            if secret and not subscription.is_subscription(conn):  # abbonamento: mai credenziali salvate
                conn.secret_name = keys.ai_secret_name(conn.id)
                vault.put_secret(conn.secret_name, secret)
            session.add(conn)
            session.commit()
            key_id = conn.id
        elif body.service in keys.services():
            key_id = keys.add_key(session, body.service, body.values, body.label).id
        else:
            raise HTTPException(422, "Servizio sconosciuto")
    except VaultLocked:
        raise HTTPException(409, LOCKED) from None
    pending = _pending.pop(_fingerprint(body), None)
    if pending is not None:  # l'esito della «Verifica» resta salvato con la chiave (§6.4)
        overview_mod.save_check(session, key_id, pending)
    return _one(session, key_id, admin.id)


@router.patch("/{key_id}", response_model=KeyOut)
def patch_key(key_id: uuid.UUID, body: KeyPatchIn, session: SessionDep, admin: AdminUser) -> KeyOut:
    found = _find(session, key_id, admin.id)
    sent = body.model_fields_set
    if body.label is not None and body.label.strip():
        found.label = body.label.strip()[:80]
    if isinstance(found, ProviderConnection):
        if "credit_loaded_eur" in sent:  # «Ho ricaricato»: nuovo importo e nuova data
            found.credit_loaded_eur = body.credit_loaded_eur
            found.credit_loaded_at = datetime.now(UTC) if body.credit_loaded_eur is not None else None
        if "monthly_budget_eur" in sent:
            found.monthly_budget_eur = body.monthly_budget_eur
    session.add(found)
    session.commit()
    if body.first and isinstance(found, ServiceKey):
        keys.move_first(session, found)
    if "alert_below" in sent:
        status = session.get(KeyStatus, str(key_id)) or KeyStatus(key_ref=str(key_id))
        status.alert_below = body.alert_below
        session.add(status)
        session.commit()
    return _one(session, key_id, admin.id)


@router.delete("/{key_id}", response_model=Message)
def delete_key(key_id: uuid.UUID, session: SessionDep, admin: AdminUser) -> Message:
    found = _find(session, key_id, admin.id)
    if isinstance(found, ServiceKey):
        keys.delete_key(session, found)
    else:
        if found.secret_name:
            vault.delete_secret(found.secret_name)
        status = session.get(KeyStatus, str(key_id))
        if status:
            session.delete(status)
        session.delete(found)
        session.commit()
    return Message(message="Chiave eliminata")


@router.post("/{key_id}/verify", response_model=KeyOut)
def verify_saved_key(key_id: uuid.UUID, session: SessionDep, admin: AdminUser) -> KeyOut:
    """«Verifica di nuovo»: aggiorna l'elenco salvato di modelli o servizi."""
    found = _find(session, key_id, admin.id)
    _throttle(str(key_id))
    try:
        if isinstance(found, ProviderConnection):
            secret = vault.get_secret(found.secret_name) if found.secret_name else None
            result = ai_keycheck.check_ai(found, secret)
        else:
            result = svc_keycheck.check_service(found.service, keys.key_values(found))
    except VaultLocked:
        raise HTTPException(409, "Sblocca la cassaforte per verificare la chiave") from None
    overview_mod.save_check(session, key_id, result)
    return _one(session, key_id, admin.id)
