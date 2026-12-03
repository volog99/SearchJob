"""Ollama finto con un modello NuExtract: risponde nel formato di NuExtract e registra i corpi delle richieste."""

import json
from typing import Any

import httpx


class FakeNuExtractServer:
    """Trasporto httpx finto per `/v1/chat/completions`: nessuna rete, nessun modello vero."""

    def __init__(self, replies: list[dict | str]) -> None:
        self.replies = list(replies)  # oggetti estratti (come li scrive NuExtract) o testo grezzo
        self.bodies: list[dict[str, Any]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json={"data": [{"id": "nuextract3-searchjob:latest"}]})
        body = json.loads(request.content)
        self.bodies.append(body)
        item = self.replies.pop(0) if self.replies else {}
        text = item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)
        return httpx.Response(200, json={
            "model": body["model"], "usage": {"prompt_tokens": 120, "completion_tokens": 60},
            "choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": "stop"}]})

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.handler))
