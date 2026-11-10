"""Provider Anthropic (API Messages) via httpx, senza SDK."""

import httpx

from searchjob.ai.providers.base import Completion, Usage, send

API = "https://api.anthropic.com/v1"


class AnthropicProvider:
    name = "anthropic"
    is_local = False

    def __init__(self, api_key: str, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(timeout=120)
        self._headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}

    def complete(
        self, messages: list[dict], *, model: str, system: str | None = None,
        json_schema: dict | None = None, max_tokens: int = 4096,
    ) -> Completion:
        body: dict = {"model": model, "max_tokens": max_tokens, "messages": messages}
        if system:
            body["system"] = system
        data = send(self._client, "POST", f"{API}/messages", json=body, headers=self._headers).json()
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        usage = data.get("usage", {})
        return Completion(text, Usage(usage.get("input_tokens", 0), usage.get("output_tokens", 0)),
                          data.get("model", model), truncated=data.get("stop_reason") == "max_tokens")

    def list_models(self) -> list[str]:
        data = send(self._client, "GET", f"{API}/models", headers=self._headers).json()
        return [m["id"] for m in data.get("data", [])]
