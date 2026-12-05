"""Provider finto per i test: nessun token, nessuna rete. Registra ogni chiamata (`calls`) e sa dire quale testo e
quali immagini ha ricevuto (`sent_text`, `sent_images`): così un test prova che cosa è uscito dal PC."""

import base64

from searchjob.ai.providers.base import Completion, ProviderError, Usage


class FakeProvider:
    def __init__(self, responses: list[str | Completion | ProviderError], *, is_local: bool = False,
                 name: str = "fake", models: list[str] | None = None, accepts_images: bool = True) -> None:
        self.responses = list(responses)
        self.is_local = is_local
        self.accepts_images = accepts_images
        self.name = name
        self.models = models or ["fake-model"]
        self.calls: list[dict] = []

    def complete(self, messages: list[dict], *, model: str, system: str | None = None,
                 json_schema: dict | None = None, max_tokens: int = 4096) -> Completion:
        self.calls.append({"messages": messages, "model": model, "system": system, "max_tokens": max_tokens})
        item = self.responses.pop(0) if self.responses else "{}"
        if isinstance(item, ProviderError):
            raise item
        if isinstance(item, Completion):  # per simulare una risposta troncata (truncated=True)
            return item
        return Completion(item, Usage(100, 50), model)

    def list_models(self) -> list[str]:
        return list(self.models)

    def sent_text(self) -> str:
        """Tutto il testo ricevuto (system e messaggi), senza le immagini."""
        out = []
        for call in self.calls:
            out.append(call["system"] or "")
            for m in call["messages"]:
                content = m.get("content")
                parts = content if isinstance(content, list) else [{"type": "text", "text": content or ""}]
                out += [str(p.get("text") or "") for p in parts if p.get("type") == "text"]
        return "\n".join(out)

    def sent_images(self) -> list[bytes]:
        """Le immagini ricevute (parti `image_url` in linea), decodificate."""
        return [base64.b64decode(p["image_url"]["url"].split(",", 1)[1])
                for call in self.calls for m in call["messages"] if isinstance(m.get("content"), list)
                for p in m["content"] if p.get("type") == "image_url"]
