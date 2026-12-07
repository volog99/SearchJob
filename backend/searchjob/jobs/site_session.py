"""Sessione di accesso a un sito con area riservata («Impara un sito», F56).

I cookie stanno solo nella cassaforte CHIUSA (`site:<fonte>:cookies`, mai il livello delle chiavi sempre aperto) e ogni
loro valore si registra in `core.redact`: da lì non esce né nei log né negli errori. Cassaforte chiusa = `VaultLocked`."""

import json
import uuid
from typing import Any
from urllib.parse import urlsplit

import httpx

from searchjob.core import redact
from searchjob.core.vault import Vault, vault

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


def same_host(url: str, other: str) -> bool:
    """La pagina di accesso sta sullo stesso sito della fonte (www. a parte)."""
    def bare(u: str) -> str:
        return (urlsplit(u).hostname or "").lower().removeprefix("www.")
    return bool(bare(url)) and bare(url) == bare(other)


def has(source_id: uuid.UUID, *, store: Vault | None = None) -> bool:
    return (store or vault).has_secret(secret_name(source_id))


def forget(source_id: uuid.UUID, *, store: Vault | None = None) -> None:
    """«Dimentica credenziali»: i cookie escono dalla cassaforte."""
    (store or vault).delete_secret(secret_name(source_id))


def for_url(cookies: list[dict[str, Any]], url: str) -> dict[str, str]:
    """I cookie che valgono per questo indirizzo (dominio e percorso), pronti per un client HTTP."""
    parts = urlsplit(url)
    host, path = (parts.hostname or "").lower(), parts.path or "/"
    out: dict[str, str] = {}
    for c in cookies:
        domain = str(c.get("domain") or "").lower().lstrip(".")
        if not domain or host != domain and not host.endswith("." + domain):
            continue
        if not path.startswith(str(c.get("path") or "/")):
            continue
        if c.get("secure") and parts.scheme != "https" and host not in ("localhost", "127.0.0.1"):
            continue
        out[str(c["name"])] = str(c["value"])
    return out


def client(cookies: list[dict[str, Any]], **options: Any) -> httpx.Client:
    """Client HTTP che a ogni richiesta, anche dopo un redirect, manda solo i cookie di quell'indirizzo."""

    def attach(request: httpx.Request) -> None:
        request.headers.pop("Cookie", None)
        own = for_url(cookies, str(request.url))
        if own:
            request.headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in own.items())

    return httpx.Client(event_hooks={"request": [attach]}, **options)
