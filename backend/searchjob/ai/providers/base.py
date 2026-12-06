"""Interfaccia comune dei provider AI."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal, Protocol

import httpx

from searchjob.core.errors import described
from searchjob.core.redact import scrub


@lru_cache(maxsize=4)
def shared_client(timeout: float) -> httpx.Client:
    """Un client HTTP per durata d'attesa, riusato da tutti i provider: connessioni tenute aperte (P8)."""
    return httpx.Client(timeout=timeout)

ErrorKind = Literal["auth", "rate_limit", "unavailable", "bad_request", "timeout"]


@dataclass
class Usage:
    input_tokens: int  # solo la parte non in cache (come l'API): il totale è `prompt_tokens`
    output_tokens: int
    cache_write_tokens: int = 0  # scritti in cache (costano 1,25× l'input)
    cache_read_tokens: int = 0  # letti dalla cache (costano 0,1×, 0,05× sui modelli 5.5)

    @property
    def prompt_tokens(self) -> int:
        return self.input_tokens + self.cache_write_tokens + self.cache_read_tokens


@dataclass
class Completion:
    text: str
    usage: Usage
    model: str
    truncated: bool = False  # risposta interrotta dal limite di token (JSON quasi sempre incompleto)
    adjusted: str = ""  # cosa l'adattatore ha tolto per rispettare lo schema (solo conteggi, es. NuExtract)


class ProviderError(Exception):
    def __init__(self, kind: ErrorKind, message: str = "") -> None:
        super().__init__(scrub(message) or kind)  # mai una chiave nel testo di un errore (decisione D)
        self.kind = kind


class Provider(Protocol):
    name: str
    is_local: bool
    accepts_images: bool  # riceve le parti `image_url` dei messaggi (il runner salta chi non le accetta)

    def complete(
        self, messages: list[dict], *, model: str, system: str | None = None,
        json_schema: dict | None = None, max_tokens: int = 4096,
    ) -> Completion: ...

    def list_models(self) -> list[str]: ...


def has_images(messages: list[dict[str, Any]]) -> bool:
    """Qualche messaggio ha una parte immagine (`image_url`, formato OpenAI, come le costruisce il runner)?"""
    return any(isinstance(m.get("content"), list) and any(isinstance(p, dict) and p.get("type") == "image_url"
                                                          for p in m["content"]) for m in messages)


def error_from_status(status: int, body: str = "") -> ProviderError:
    if status in (401, 403):
        return ProviderError("auth", f"Chiave non valida o senza permessi ({status})")
    if status == 429:
        return ProviderError("rate_limit", "Limite di richieste raggiunto")
    if status >= 500:
        return ProviderError("unavailable", f"Servizio non disponibile ({status})")
    return ProviderError("bad_request", f"Richiesta rifiutata ({status}) {body[:200]}")


def send(client: httpx.Client, method: str, url: str, **kwargs: object) -> httpx.Response:
    try:
        response = client.request(method, url, **kwargs)  # type: ignore[arg-type]
    except httpx.TransportError as exc:
        raise ProviderError("unavailable", described("Impossibile raggiungere il servizio", exc)) from exc
    except (httpx.HTTPError, httpx.InvalidURL) as exc:  # redirect infiniti, risposta compressa rotta…
        raise ProviderError("unavailable", described("Risposta del servizio non valida", exc)) from exc
    if response.status_code >= 400:
        raise error_from_status(response.status_code, response.text)
    return response


@contextmanager
def readable() -> Iterator[None]:
    """Risposta illeggibile (non JSON, campi mancanti o del tipo sbagliato) → ProviderError: il runner passa oltre."""
    try:
        yield
    except (ValueError, TypeError, KeyError, AttributeError, IndexError) as exc:
        raise ProviderError("unavailable", "Risposta del servizio non leggibile") from exc
