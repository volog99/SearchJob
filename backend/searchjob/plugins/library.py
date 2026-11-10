"""Libreria dei plugin `catalog/plugins.yaml` (spec Selezione rapida §5.4): si scarica il pacchetto, si controlla
l'impronta SHA-256 e si passa dalla stessa validazione del caricamento .zip. Solo amministratore (lo fa la rotta)."""

import hashlib
import uuid
from typing import Any
from urllib.parse import urlparse

import httpx

from searchjob.catalog.files import load_yaml
from searchjob.core.errors import friendly
from searchjob.plugins.install import MAX_BYTES, PluginError, save_plugin

TIMEOUT = 30.0


def download(url: str) -> bytes:
    """Scarica al massimo MAX_BYTES da un indirizzo https."""
    if urlparse(url).scheme != "https":
        raise PluginError("Il pacchetto si scarica solo da un indirizzo https")
    try:
        with httpx.stream("GET", url, timeout=TIMEOUT, follow_redirects=True) as response:
            response.raise_for_status()
            data = bytearray()
            for chunk in response.iter_bytes():
                data.extend(chunk)
                if len(data) > MAX_BYTES:
                    raise PluginError("Plugin troppo grande (massimo 5 MB)")
            return bytes(data)
    except httpx.HTTPError as exc:
        raise PluginError(f"Download non riuscito: {friendly(exc)}") from None


def install(session: Any, item_id: str, installed_by: uuid.UUID, *, replace: bool = False) -> Any:
    """KeyError se la voce non è in libreria; PluginError se manca o non torna l'impronta."""
    entry = load_yaml("plugins.yaml")[item_id] or {}
    url, expected = str(entry.get("url") or ""), str(entry.get("sha256") or "").lower()
    if not url or len(expected) != 64:
        raise PluginError("La voce della libreria non ha l'impronta SHA-256 del pacchetto")
    data = download(url)
    if hashlib.sha256(data).hexdigest() != expected:
        raise PluginError("Il pacchetto scaricato non corrisponde all'impronta SHA-256 della libreria")
    return save_plugin(session, data, installed_by, replace=replace)
