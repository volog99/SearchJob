"""Sessione di accesso a un sito con area riservata («Impara un sito», F56).

I cookie stanno solo nella cassaforte CHIUSA (`site:<fonte>:cookies`, mai il livello delle chiavi sempre aperto) e ogni
loro valore si registra in `core.redact`: da lì non esce né nei log né negli errori. Cassaforte chiusa = `VaultLocked`."""

import json
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

import httpx

from searchjob.core import redact
from searchjob.core.vault import Vault, VaultLocked, vault
from searchjob.jobs.domains import same_site

_KEEP = ("name", "value", "domain", "path", "expires", "httpOnly", "secure", "sameSite")


def secret_name(source_id: uuid.UUID) -> str:
    return f"site:{source_id}:cookies"


def _clean(cookies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{k: c[k] for k in _KEEP if k in c} for c in cookies if c.get("name") and c.get("value")]


def save(source_id: uuid.UUID, cookies: list[dict[str, Any]], *, store: Vault | None = None) -> int:
    kept = _clean(cookies)
    for c in kept:
        redact.remember(str(c["value"]))
    (store or vault).put_secret(secret_name(source_id), json.dumps(kept))
    return len(kept)


def load(source_id: uuid.UUID, *, store: Vault | None = None) -> list[dict[str, Any]]:
    raw = (store or vault).get_secret(secret_name(source_id))
    if not raw:
        return []
    try:
        cookies = json.loads(raw)
    except ValueError:
        return []
    if not isinstance(cookies, list):
        return []
    for c in cookies:
        if isinstance(c, dict) and c.get("value"):
            redact.remember(str(c["value"]))
    return cookies


def has(source_id: uuid.UUID, *, store: Vault | None = None) -> bool:
    return (store or vault).has_secret(secret_name(source_id))


def expires_at(source_id: uuid.UUID, *, store: Vault | None = None) -> datetime | None:
    """Quando scade la sessione: il cookie con scadenza che scade per primo. Nessuna data (solo cookie di sessione,
    cassaforte chiusa, niente salvato) = la sessione dura finché il sito la tiene aperta."""
    try:
        cookies = load(source_id, store=store)
    except VaultLocked:
        return None
    stamps = [float(c["expires"]) for c in cookies
              if isinstance(c, dict) and isinstance(c.get("expires"), int | float) and c["expires"] > 0]
    return datetime.fromtimestamp(min(stamps), UTC) if stamps else None


def forget(source_id: uuid.UUID, *, store: Vault | None = None) -> None:
    """«Dimentica credenziali»: i cookie escono dalla cassaforte."""
    (store or vault).delete_secret(secret_name(source_id))


def for_url(cookies: list[dict[str, Any]], url: str) -> dict[str, str]:
    """I cookie che valgono per questo indirizzo (stesso dominio registrabile e percorso), pronti per un client HTTP.
    Un cookie senza dominio non parte mai."""
    parts = urlsplit(url)
    host, path = (parts.hostname or "").lower(), parts.path or "/"
    out: dict[str, str] = {}
    for c in cookies:
        domain = str(c.get("domain") or "").lower().lstrip(".")
        if not domain or not same_site(url, f"http://{domain}/"):
            continue
        if not path.startswith(str(c.get("path") or "/")):
            continue
        if c.get("secure") and parts.scheme != "https" and host not in ("localhost", "127.0.0.1"):
            continue
        out[str(c["name"])] = str(c["value"])
    return out


def client(cookies: list[dict[str, Any]], *, origin: str, **options: Any) -> httpx.Client:
    """Client HTTP che a ogni richiesta, anche dopo un redirect, manda i cookie di quell'indirizzo solo se sta nel
    dominio registrabile di `origin` (il sito della fonte)."""

    def attach(request: httpx.Request) -> None:
        request.headers.pop("Cookie", None)
        url = str(request.url)
        own = for_url(cookies, url) if same_site(url, origin) else {}
        if own:
            request.headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in own.items())

    return httpx.Client(event_hooks={"request": [attach]}, **options)
