"""Provider compatibili con l'API OpenAI: OpenAI, OpenRouter, DeepSeek, Mistral, Gemini, Ollama, LM Studio."""

import time
from typing import Any

import httpx

from searchjob.ai.providers.base import (
    Completion,
    ProviderError,
    Usage,
    has_images,
    readable,
    send,
    shared_client,
)

# Foto lette sul PC (misure del 05/12/2026, GPU da 8 GB): un modello che ci sta legge una pagina in 10-30 s (circa
# 80 token/s, al massimo ~50 s per 4096 token); uno che non ci sta non risponde in 300 s.
LOCAL_IMAGE_TIMEOUT = 90
SILENT_PAUSE = 600  # dopo un modello muto, per 10 minuti non gli si mandano altre foto
silent_until: dict[tuple[str, str], float] = {}  # (indirizzo, modello) → `time.monotonic()` di fine pausa
SILENT = (f"il modello sul PC non risponde (oltre {LOCAL_IMAGE_TIMEOUT} s): "
          f"per {SILENT_PAUSE // 60} minuti non gli si mandano altre foto")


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
        url = f"{self._base}/chat/completions"
        if self.is_local and has_images(messages):
            response = self._send_photo(url, body)
        else:
            response = send(self._client, "POST", url, json=body, headers=self._headers)
        with readable():
            data = response.json()
            choice = (data.get("choices") or [{}])[0]
            text = choice.get("message", {}).get("content") or ""
            usage = data.get("usage") or {}
            return Completion(text, Usage(int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0))),
                              data.get("model", model), truncated=choice.get("finish_reason") == "length")

    def _send_photo(self, url: str, body: dict) -> httpx.Response:
        """Foto a un modello sul PC: attesa corta, poi pausa. Su Ollama senza «thinking»: per trascrivere non serve
        e allunga la risposta (qwen3.5:4b: 22 s contro 9)."""
        key = (self._base, str(body["model"]))
        if time.monotonic() < silent_until.get(key, 0):
            raise ProviderError("unavailable", SILENT)
        if self.name == "ollama":
            body = {"reasoning_effort": "none", **body}
        try:
            return send(self._client, "POST", url, json=body, headers=self._headers, timeout=LOCAL_IMAGE_TIMEOUT)
        except ProviderError as exc:
            if not isinstance(exc.__cause__, httpx.ReadTimeout):  # server spento o altro errore: nessuna pausa
                raise
            silent_until[key] = time.monotonic() + SILENT_PAUSE
            raise ProviderError("timeout", SILENT) from exc

    def list_models(self) -> list[str]:
        response = send(self._client, "GET", f"{self._base}/models", headers=self._headers)
        with readable():
            return [str(m["id"]) for m in response.json().get("data", [])]
