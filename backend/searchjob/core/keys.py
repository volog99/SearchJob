"""Registro unico delle chiavi API (spec Selezione rapida §6.3): nomi nella cassaforte, ordine e uso.

Nessun modulo scrive a mano il nome di un segreto: chiede qui `get_key(servizio)` o `secret_name(...)`.
"""

import json
import logging
import uuid
from typing import Any

from sqlalchemy import update
from sqlmodel import Session, col, select

from searchjob.catalog.files import load_yaml
from searchjob.core import clock
from searchjob.core.keys_models import KeyStatus, KeyUsage, ServiceKey
from searchjob.core.vault import vault

log = logging.getLogger(__name__)

DEFAULT_LABEL = "Principale"
LEGACY_FIELDS = ("_pair", "_json")  # segreti migrati dal vecchio formato: "id:chiave" e JSON di Reddit


def services() -> dict[str, dict[str, Any]]:
    """Servizi non AI con chiave, da `catalog/keys.yaml`."""
    return {str(k): v for k, v in load_yaml("keys.yaml").items() if isinstance(v, dict)}


def fields_of(service: str) -> list[str]:
    return [str(f["id"]) for f in services().get(service, {}).get("campi") or [] if f.get("id")]


def secret_name(key_id: uuid.UUID | str, field: str) -> str:
    return f"key:{key_id}:{field}"


def ai_secret_name(conn_id: uuid.UUID | str) -> str:
    """Nome del segreto di una connessione AI (resta quello di sempre, compatibile)."""
    return f"api:{conn_id}"


def library_secret_name(name: str) -> str:
    """Segreto comune salvato dalla libreria dei connettori (`cassaforte` in catalog/connectors.yaml)."""
    return f"api:{name}"


def _engine() -> Any:
    return vault.engine


def list_keys(session: Session, service: str | None = None) -> list[ServiceKey]:
    q = select(ServiceKey).order_by(col(ServiceKey.service), col(ServiceKey.position), col(ServiceKey.created_at))
    if service:
        q = q.where(ServiceKey.service == service)
    return list(session.exec(q).all())


def _ordered_ok(session: Session, service: str) -> list[ServiceKey]:
    """Chiavi in ordine, con quelle che non funzionano in fondo (si usa la prima funzionante)."""
    keys = list_keys(session, service)
    status = {s.key_ref: s.ok for s in session.exec(
        select(KeyStatus).where(col(KeyStatus.key_ref).in_([str(k.id) for k in keys]))).all()} if keys else {}
    return sorted(keys, key=lambda k: status.get(str(k.id)) is False)


def has_key(service: str) -> bool:
    """Vero se esiste una chiave completa (funziona anche con la cassaforte bloccata)."""
    with Session(_engine()) as s:
        keys = list_keys(s, service)
    need = fields_of(service)
    return any(all(vault.has_secret(secret_name(k.id, f)) for f in need)
               or any(vault.has_secret(secret_name(k.id, f)) for f in LEGACY_FIELDS) for k in keys)


def _legacy(key_id: uuid.UUID, need: list[str]) -> dict[str, str]:
    """Valori di una chiave migrata dal vecchio formato (letti solo se mancano i campi nuovi)."""
    pair = vault.get_secret(secret_name(key_id, "_pair"))
    if pair and len(need) == 2:
        first, _, second = pair.partition(":")
        return {need[0]: first.strip(), need[1]: second.strip()}
    raw = vault.get_secret(secret_name(key_id, "_json"))
    try:
        data = json.loads(raw) if raw else {}
    except ValueError:
        return {}
    return {f: str(data.get(f) or "") for f in need} if isinstance(data, dict) else {}


def key_values(key: ServiceKey) -> dict[str, str]:
    """Campi di una chiave salvata (anche se migrata dal vecchio formato). Cassaforte bloccata → `VaultLocked`."""
    need = fields_of(key.service)
    values = {f: vault.get_secret(secret_name(key.id, f)) or "" for f in need}
    if need and not all(values.values()):
        values = {**values, **{f: v for f, v in _legacy(key.id, need).items() if v}}
    return values


def get_key(service: str) -> dict[str, str] | None:
    """Campi della prima chiave completa e funzionante, con `_id`. Cassaforte bloccata → `VaultLocked`."""
    need = fields_of(service)
    with Session(_engine()) as s:
        keys = _ordered_ok(s, service)
    for k in keys:
        values = key_values(k)
        if need and all(values.values()):
            return {**values, "_id": str(k.id)}
    return None


def _unique_label(session: Session, service: str, label: str | None) -> str:
    base = (label or "").strip() or DEFAULT_LABEL
    taken = {k.label for k in list_keys(session, service)}
    if base not in taken:
        return base
    n = 2
    while f"{base} {n}" in taken:
        n += 1
    return f"{base} {n}"


def add_key(session: Session, service: str, values: dict[str, str], label: str | None = None) -> ServiceKey:
    """Salva una chiave nuova in fondo all'ordine. I campi vanno nella cassaforte, mai in tabella."""
    keys = list_keys(session, service)
    key = ServiceKey(service=service, label=_unique_label(session, service, label),
                     position=max((k.position for k in keys), default=-1) + 1)
    for field in fields_of(service):
        value = (values.get(field) or "").strip()
        if value:
            vault.put_secret(secret_name(key.id, field), value)
    session.add(key)
    session.commit()
    session.refresh(key)
    return key


def delete_key(session: Session, key: ServiceKey) -> None:
    for field in [*fields_of(key.service), *LEGACY_FIELDS]:
        vault.delete_secret(secret_name(key.id, field))
    status = session.get(KeyStatus, str(key.id))
    if status:
        session.delete(status)
    session.delete(key)
    session.commit()


def move_first(session: Session, key: ServiceKey) -> None:
    """«Usa per prima»: la chiave passa in cima, le altre scalano mantenendo l'ordine."""
    others = [k for k in list_keys(session, key.service) if k.id != key.id]
    for i, k in enumerate([key, *others]):
        k.position = i
        session.add(k)
    session.commit()


def record_use(key_id: uuid.UUID | str | None, n: int = 1) -> None:
    """Conta le richieste del mese (Roma) di una chiave non AI. Un errore qui non ferma mai la ricerca."""
    if not key_id:
        return
    try:
        kid = key_id if isinstance(key_id, uuid.UUID) else uuid.UUID(str(key_id))
        month = clock.month_key()
        with Session(_engine()) as s:
            done = s.exec(update(KeyUsage).where(col(KeyUsage.key_id) == kid, col(KeyUsage.month) == month)  # type: ignore[call-overload]
                          .values(requests=KeyUsage.requests + n))
            if not done.rowcount:
                s.add(KeyUsage(key_id=kid, month=month, requests=n))
            s.commit()
    except Exception:  # noqa: BLE001 - il conteggio è solo informativo
        log.warning("Uso della chiave non registrato", exc_info=True)
