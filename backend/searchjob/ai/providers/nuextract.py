"""NuExtract (NuMind, Apache-2.0) su Ollama: estrazione locale nel formato del modello.

NuExtract non segue un system prompt con lo JSON Schema: vuole il template in un messaggio `template`, le istruzioni
in `instructions` e il documento in `user` (template di chat letto con `ollama show numind/nuextract3:q4_k_m
--template`). Il ragionamento va spento (`reasoning_effort: "none"`) e `response_format` non si manda. Gli altri
modelli dello stesso Ollama passano invariati al provider compatibile OpenAI.
"""

import json
from typing import Any

import jsonschema  # type: ignore[import-untyped]

from searchjob.ai.jsonutil import extract_json
from searchjob.ai.providers.base import Completion
from searchjob.ai.providers.openai_compat import OpenAICompatProvider

_FORMATS = {"email": "email", "date": "date", "date-time": "date-time"}
_NUMBERS = {"integer", "number"}


def is_nuextract(model: str) -> bool:
    return "nuextract" in (model or "").lower()


def _type(schema: dict[str, Any]) -> str | None:
    kind = schema.get("type")
    if isinstance(kind, list):  # es. [string, "null"]: conta il primo tipo non nullo
        kind = next((k for k in kind if k != "null"), None)
    return kind


def to_template(schema: dict[str, Any]) -> Any:
    """JSON Schema del ruolo → template NuExtract (oggetto campo→tipo, liste come `[{…}]`)."""
    kind = _type(schema)
    if kind == "object" or "properties" in schema:
        return {name: to_template(sub) for name, sub in (schema.get("properties") or {}).items()}
    if kind == "array":
        return [to_template(schema.get("items") or {})]
    if schema.get("enum"):
        return [str(v) for v in schema["enum"] if v is not None]
    if kind in _NUMBERS:
        return kind
    return _FORMATS.get(schema.get("format", ""), "verbatim-string")  # copia dal testo: regge la verifica di fedeltà


def fit(value: Any, schema: dict[str, Any]) -> Any:
    """Adatta la risposta ai limiti dello schema che il template non esprime: lunghezze, numero di elementi, voci
    senza i campi obbligatori (scartate), lista mancante (vuota). Il resto lo valida il runner come sempre."""
    kind = _type(schema)
    if kind == "array":
        if value is None and "null" not in (schema.get("type") or []):
            return []
        if not isinstance(value, list):
            return value
        items = schema.get("items") or {}
        kept = [fit(v, items) for v in value]
        kept = [v for v in kept if jsonschema.Draft202012Validator(items).is_valid(v)]
        return kept[: schema["maxItems"]] if "maxItems" in schema else kept
    if isinstance(value, dict):
        props = schema.get("properties") or {}
        return {k: fit(v, props[k]) if k in props else v for k, v in value.items()}
    if isinstance(value, str) and "maxLength" in schema:
        return value[: schema["maxLength"]]
    return value


def _document(messages: list[dict[str, Any]]) -> Any:
    """Il testo da cui estrarre: il primo messaggio dell'utente. Se è il payload JSON di un ruolo con `testo`, solo
    quello (niente url né chiavi intorno). I turni di correzione dopo non si mandano: NuExtract non conversa."""
    content = next((m.get("content") for m in messages if m.get("role") == "user"), "")
    if isinstance(content, str):
        try:
            payload = json.loads(content)
        except ValueError:
            return content
        if isinstance(payload, dict) and isinstance(payload.get("testo"), str):
            return payload["testo"]
    return content


class NuExtractProvider:
    def __init__(self, inner: OpenAICompatProvider) -> None:
        self._inner = inner
        self.name = inner.name
        self.is_local = inner.is_local

    def complete(
        self, messages: list[dict[str, Any]], *, model: str, system: str | None = None,
        json_schema: dict[str, Any] | None = None, max_tokens: int = 4096,
    ) -> Completion:
        if not is_nuextract(model):
            return self._inner.complete(messages, model=model, system=system, json_schema=json_schema,
                                        max_tokens=max_tokens)
        msgs = [{"role": "template", "content": json.dumps(to_template(json_schema), ensure_ascii=False)}] \
            if json_schema else []
        if system:
            msgs.append({"role": "instructions", "content": system})
        msgs.append({"role": "user", "content": _document(messages)})
        out = self._inner.complete(msgs, model=model, max_tokens=max_tokens, extra={"reasoning_effort": "none"})
        if json_schema:
            try:
                out.text = json.dumps(fit(extract_json(out.text), json_schema), ensure_ascii=False)
            except ValueError:
                pass  # JSON rotto: lo segnala il runner come output non valido
        return out

    def list_models(self) -> list[str]:
        return self._inner.list_models()
