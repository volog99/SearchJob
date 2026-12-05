"""Provider compatibili con l'API OpenAI: OpenAI, OpenRouter, DeepSeek, Mistral, Gemini, Ollama, LM Studio."""

from typing import Any

import httpx

from searchjob.ai.providers.base import Completion, Usage, readable, send, shared_client


class OpenAICompatProvider:
    accepts_images = True  # parti `image_url`: il formato è già quello dell'API (il modello deve avere la visione)

    def __init__(self, base_url: str, api_key: str | None, *, is_local: bool,
                 name: str = "openai_compat", client: httpx.Client | None = None) -> None:
        self.name = name
        self.is_local = is_local
        self._base = base_url.rstrip("/")
        self._client = client or shared_client(300 if is_local else 120)
        self._headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    def complete(
        self, messages: list[dict], *, model: str, system: str | None = None,
        json_schema: dict | None = None, max_tokens: int = 4096, extra: dict[str, Any] | None = None,
    ) -> Completion:
        """`extra`: campi in più nel corpo della richiesta (es. `reasoning_effort` per NuExtract)."""
        msgs = ([{"role": "system", "content": system}] if system else []) + messages
        body: dict = {"model": model, "messages": msgs, "max_tokens": max_tokens, **(extra or {})}
        if json_schema is not None:
            body["response_format"] = {"type": "json_object"}
        response = send(self._client, "POST", f"{self._base}/chat/completions", json=body, headers=self._headers)
        with readable():
            data = response.json()
            choice = (data.get("choices") or [{}])[0]
            text = choice.get("message", {}).get("content") or ""
            usage = data.get("usage") or {}
            return Completion(text, Usage(int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0))),
                              data.get("model", model), truncated=choice.get("finish_reason") == "length")

    def list_models(self) -> list[str]:
        response = send(self._client, "GET", f"{self._base}/models", headers=self._headers)
        with readable():
            return [str(m["id"]) for m in response.json().get("data", [])]
