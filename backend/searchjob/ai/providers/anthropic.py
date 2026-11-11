"""Provider Anthropic (API Messages) via httpx, senza SDK."""

import httpx

from searchjob.ai.providers.base import Completion, Usage, readable, send, shared_client

API = "https://api.anthropic.com/v1"


class AnthropicProvider:
    name = "anthropic"
    is_local = False

    def __init__(self, api_key: str, client: httpx.Client | None = None) -> None:
        self._client = client or shared_client(120)
        self._headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01"}

    def complete(
        self, messages: list[dict], *, model: str, system: str | None = None,
        json_schema: dict | None = None, max_tokens: int = 4096,
    ) -> Completion:
        body: dict = {"model": model, "max_tokens": max_tokens, "messages": messages}
        if system:
            body["system"] = system
        response = send(self._client, "POST", f"{API}/messages", json=body, headers=self._headers)
        with readable():
            data = response.json()
            text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
            usage = data.get("usage") or {}
            return Completion(text, Usage(int(usage.get("input_tokens", 0)), int(usage.get("output_tokens", 0))),
                              data.get("model", model), truncated=data.get("stop_reason") == "max_tokens")

    def list_models(self) -> list[str]:
        response = send(self._client, "GET", f"{API}/models", headers=self._headers)
        with readable():
            return [str(m["id"]) for m in response.json().get("data", [])]
