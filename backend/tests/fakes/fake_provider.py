"""Provider finto per i test: nessun token, nessuna rete."""

from searchjob.ai.providers.base import Completion, ProviderError, Usage


class FakeProvider:
    def __init__(self, responses: list[str | Completion | ProviderError], *, is_local: bool = False,
                 name: str = "fake", models: list[str] | None = None) -> None:
        self.responses = list(responses)
        self.is_local = is_local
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
