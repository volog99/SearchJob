"""Ricerca web per scoprire nuove fonti: ddgs (gratis, senza chiave) oppure Tavily o Brave (chiavi `api:tavily`, `api:brave`).
La ricerca integrata del provider AI richiede il tool use: arriverà nella Fase 3."""

from typing import Protocol

import httpx
from ddgs import DDGS
from pydantic import BaseModel

from searchjob.core import keys
from searchjob.core.errors import friendly
from searchjob.core.vault import VaultLocked, vault


class WebResult(BaseModel):
    url: str
    title: str = ""
    snippet: str = ""


class SearchBackend(Protocol):
    last_error: str | None

    def search(self, query: str, max_results: int = 10) -> list[WebResult]: ...


class DdgsBackend:
    def __init__(self) -> None:
        self.last_error: str | None = None

    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
        try:
            items = DDGS().text(query, region="it-it", safesearch="moderate", max_results=max_results)
        except Exception as exc:  # noqa: BLE001 - limiti e blocchi del motore: si prosegue senza risultati
            self.last_error = f"Ricerca web non riuscita: {friendly(exc)}"
            return []
        self.last_error = None
        return [WebResult(url=i["href"], title=i.get("title") or "", snippet=i.get("body") or "")
                for i in items if i.get("href")]


class TavilyBackend:
    URL = "https://api.tavily.com/search"

    def __init__(self, key: str, client: httpx.Client | None = None, key_id: str | None = None) -> None:
        self.key, self.client, self.last_error = key, client, None  # senza client: uno nuovo per ricerca, chiuso subito
        self.key_id = key_id  # per contare le richieste del mese (§6.5)

    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
        keys.record_use(self.key_id)
        try:
            if self.client is None:
                with httpx.Client(timeout=30) as client:
                    r = client.post(self.URL, json={"query": query, "max_results": max_results},
                                    headers={"Authorization": f"Bearer {self.key}"})
            else:
                r = self.client.post(self.URL, json={"query": query, "max_results": max_results},
                                     headers={"Authorization": f"Bearer {self.key}"})
            r.raise_for_status()
            items = r.json().get("results") or []
        except (httpx.HTTPError, ValueError) as exc:
            self.last_error = f"Tavily non risponde: {friendly(exc)}"
            return []
        self.last_error = None
        return [WebResult(url=i["url"], title=i.get("title") or "", snippet=i.get("content") or "")
                for i in items if i.get("url")]


class BraveBackend:
    URL = "https://api.search.brave.com/res/v1/web/search"

    def __init__(self, key: str, client: httpx.Client | None = None, key_id: str | None = None) -> None:
        self.key, self.client, self.last_error = key, client, None
        self.key_id = key_id  # per contare le richieste del mese (§6.5)

    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
        keys.record_use(self.key_id)
        params = {"q": query, "count": min(max_results, 20), "country": "IT", "search_lang": "it"}
        headers = {"Accept": "application/json", "X-Subscription-Token": self.key}
        try:
            if self.client is None:
                with httpx.Client(timeout=30) as client:
                    r = client.get(self.URL, params=params, headers=headers)
            else:
                r = self.client.get(self.URL, params=params, headers=headers)
            r.raise_for_status()
            items = (r.json().get("web") or {}).get("results") or []
        except (httpx.HTTPError, ValueError) as exc:
            self.last_error = f"Brave Search non risponde: {friendly(exc)}"
            return []
        self.last_error = None
        return [WebResult(url=i["url"], title=i.get("title") or "", snippet=i.get("description") or "")
                for i in items if i.get("url")]


def backend_for(name: str, key: str | None, key_id: str | None = None) -> SearchBackend:
    """Servizio di ricerca per la voce `name` del catalogo connettori (usato anche da «Verifica», senza salvare)."""
    if name == "tavily" and key:
        return TavilyBackend(key, key_id=key_id)
    if name == "brave" and key:
        return BraveBackend(key, key_id=key_id)
    return DdgsBackend()


def get_backend() -> SearchBackend:
    """Il primo servizio con la chiave (Tavily, poi Brave); altrimenti ddgs, gratis.

    Prima le Chiavi API (§6.5, con il conteggio del mese), poi il segreto comune salvato dalla libreria
    dei connettori (`cassaforte` in catalog/connectors.yaml)."""
    for name in ("tavily", "brave"):
        try:
            found = keys.get_key(name)
            key = (found or {}).get("api_key") or vault.get_secret(keys.library_secret_name(name))
        except VaultLocked:
            found, key = None, None
        if key:
            return backend_for(name, key, key_id=found["_id"] if found else None)
    return DdgsBackend()
