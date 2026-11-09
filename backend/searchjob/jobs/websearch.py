"""Ricerca web per scoprire nuove fonti: ddgs (gratis, senza chiave) oppure Tavily (chiave `api:tavily`).
La ricerca integrata del provider AI richiede il tool use: arriverà nella Fase 3."""

from typing import Protocol

import httpx
from ddgs import DDGS
from pydantic import BaseModel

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
            self.last_error = f"Ricerca web non riuscita ({type(exc).__name__})"
            return []
        self.last_error = None
        return [WebResult(url=i["href"], title=i.get("title") or "", snippet=i.get("body") or "")
                for i in items if i.get("href")]


class TavilyBackend:
    URL = "https://api.tavily.com/search"

    def __init__(self, key: str, client: httpx.Client | None = None) -> None:
        self.key, self.client, self.last_error = key, client, None  # senza client: uno nuovo per ricerca, chiuso subito

    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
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
            self.last_error = f"Tavily non risponde ({type(exc).__name__})"
            return []
        self.last_error = None
        return [WebResult(url=i["url"], title=i.get("title") or "", snippet=i.get("content") or "")
                for i in items if i.get("url")]


def get_backend() -> SearchBackend:
    try:
        key = vault.get_secret("api:tavily")
    except VaultLocked:
        key = None
    return TavilyBackend(key) if key else DdgsBackend()
