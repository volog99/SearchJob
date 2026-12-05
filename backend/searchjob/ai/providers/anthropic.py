"""Provider Anthropic (API Messages) via httpx, senza SDK. Il system va in cache (spec connettori §2.1) e lo schema
JSON diventa `output_config.format`; un modello che non lo accetta si ricorda e si interroga senza."""

import re
from typing import Any

import httpx

from searchjob.ai.providers.base import (
    Completion,
    ProviderError,
    Usage,
    readable,
    send,
    shared_client,
)
from searchjob.ai.providers.schema_strict import strict_schema

API = "https://api.anthropic.com/v1"
_NO_FORMAT: set[str] = set()  # modelli che hanno rifiutato gli structured outputs (400)
_DATA_URL = re.compile(r"data:(image/(?:jpeg|png|gif|webp));base64,(.+)", re.S)


def _image_block(part: dict[str, Any]) -> dict[str, Any]:
    """Parte `image_url` (formato OpenAI, `data:` in linea) → blocco `image` con sorgente base64 dell'API Messages
    (platform.claude.com/docs/en/build-with-claude/vision, letta il 05/12/2026: JPEG, PNG, GIF, WebP)."""
    match = _DATA_URL.fullmatch(str((part.get("image_url") or {}).get("url") or ""))
    if not match:
        raise ProviderError("bad_request", "Immagine non valida: serve un'immagine in linea (JPEG, PNG, GIF, WebP)")
    return {"type": "image", "source": {"type": "base64", "media_type": match[1], "data": match[2]}}


def _messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Le immagini nel formato di Anthropic; il resto (testo, turni dell'assistente) passa com'è."""
    out = []
    for m in messages:
        content = m.get("content")
        if isinstance(content, list):
            content = [_image_block(p) if isinstance(p, dict) and p.get("type") == "image_url" else p
                       for p in content]
            m = {**m, "content": content}
        out.append(m)
    return out


class AnthropicProvider:
    name = "anthropic"
    is_local = False
    accepts_images = True

    def __init__(self, api_key: str, client: httpx.Client | None = None) -> None:
        self._client = client or shared_client(120)
        self._headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}

    def complete(
        self, messages: list[dict], *, model: str, system: str | None = None,
        json_schema: dict | None = None, max_tokens: int = 4096,
    ) -> Completion:
        body: dict = {"model": model, "max_tokens": max_tokens, "messages": _messages(messages)}
        if system:  # prefisso stabile del ruolo: in cache (sotto la soglia del modello semplicemente non scatta)
            body["system"] = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]
        if json_schema and model not in _NO_FORMAT:
            body["output_config"] = {"format": {"type": "json_schema", "schema": strict_schema(json_schema)}}
        try:
            response = send(self._client, "POST", f"{API}/messages", json=body, headers=self._headers)
        except ProviderError as exc:
            if exc.kind != "bad_request" or "output_config" not in body:
                raise
            _NO_FORMAT.add(model)  # modello senza structured outputs: lo schema resta nel system e nella validazione
            del body["output_config"]
            response = send(self._client, "POST", f"{API}/messages", json=body, headers=self._headers)
        with readable():
            data = response.json()
            text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
            u = data.get("usage") or {}
            usage = Usage(int(u.get("input_tokens") or 0), int(u.get("output_tokens") or 0),
                          int(u.get("cache_creation_input_tokens") or 0), int(u.get("cache_read_input_tokens") or 0))
            return Completion(text, usage, data.get("model", model), truncated=data.get("stop_reason") == "max_tokens")

    def list_models(self) -> list[str]:
        response = send(self._client, "GET", f"{API}/models", headers=self._headers)
        with readable():
            return [str(m["id"]) for m in response.json().get("data", [])]
