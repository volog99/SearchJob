"""Libreria dei plugin `catalog/plugins.yaml` (spec Selezione rapida §5.4): si scarica il pacchetto, si controlla
l'impronta SHA-256 e si passa dalla stessa validazione del caricamento .zip. Solo amministratore (lo fa la rotta)."""

import hashlib
import uuid
from collections.abc import Callable
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

from searchjob.catalog.files import load_yaml
from searchjob.core.errors import friendly
from searchjob.plugins.install import MAX_BYTES, PluginError, save_plugin

TIMEOUT = 30.0
MAX_REDIRECTS = 5


def download(url: str, *, private: Callable[[str], bool], client: httpx.Client | None = None) -> bytes:
    """Scarica al massimo MAX_BYTES da un indirizzo https. I redirect si seguono a mano: ogni passo resta https e
    fuori dalla rete di casa (`private`, cioè `webpolicy.private` passato dalla rotta: plugins non importa gli
    interni di jobs)."""
    http = client or httpx.Client(timeout=TIMEOUT)
    try:
        for _hop in range(MAX_REDIRECTS + 1):
            if urlparse(url).scheme != "https":
                raise PluginError("Il pacchetto si scarica solo da un indirizzo https")
            if private(url):
                raise PluginError("Il pacchetto non si scarica dalla rete di casa")
            with http.stream("GET", url, follow_redirects=False) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers.get("location", ""))
                    continue
                response.raise_for_status()
                data = bytearray()
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data) > MAX_BYTES:
                        raise PluginError("Plugin troppo grande (massimo 5 MB)")
                return bytes(data)
        raise PluginError("Il pacchetto rimanda ad altri indirizzi troppe volte")
    except httpx.HTTPError as exc:
        raise PluginError(f"Download non riuscito: {friendly(exc)}") from None
    except (httpx.InvalidURL, ValueError):  # anche un nome che non si codifica (IDNAError è un ValueError)
        raise PluginError("Il pacchetto rimanda a un indirizzo non valido") from None
    finally:
        if client is None:
            http.close()


def install(session: Any, item_id: str, installed_by: uuid.UUID, *, private: Callable[[str], bool],
            replace: bool = False) -> Any:
    """KeyError se la voce non è in libreria; PluginError se manca o non torna l'impronta."""
    entry = load_yaml("plugins.yaml")[item_id] or {}
    url, expected = str(entry.get("url") or ""), str(entry.get("sha256") or "").lower()
    if not url or len(expected) != 64:
        raise PluginError("La voce della libreria non ha l'impronta SHA-256 del pacchetto")
    data = download(url, private=private)
    if hashlib.sha256(data).hexdigest() != expected:
        raise PluginError("Il pacchetto scaricato non corrisponde all'impronta SHA-256 della libreria")
    return save_plugin(session, data, installed_by, replace=replace)
