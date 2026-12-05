"""NuExtract (NuMind, Apache-2.0) su Ollama: estrazione locale nel formato del modello.

NuExtract non segue un system prompt con lo JSON Schema: vuole il template in un messaggio `template`, le istruzioni
in `instructions` e il documento in `user` (template di chat letto con `ollama show numind/nuextract3:q4_k_m
--template`). Il ragionamento va spento (`reasoning_effort: "none"`) e `response_format` non si manda. Gli altri
modelli dello stesso Ollama passano invariati al provider compatibile OpenAI.
"""

import json
from dataclasses import dataclass
from typing import Any

import jsonschema  # type: ignore[import-untyped]

from searchjob.ai.jsonutil import extract_json
from searchjob.ai.providers.base import Completion, ProviderError, has_images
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


@dataclass
class FitReport:
    received: int = 0  # voci arrivate nelle liste
    dropped: int = 0  # scartate perché non reggono lo schema (es. titolo null)
    cut: int = 0  # tagliate oltre `maxItems`

    def text(self) -> str:
        """Solo i conteggi, mai dati della pagina: finisce negli errori degli agenti."""
        parts = [f"{self.dropped} voci scartate (campi obbligatori mancanti)"] if self.dropped else []
        return ", ".join(parts + ([f"{self.cut} tagliate oltre il limite"] if self.cut else []))


def fit(value: Any, schema: dict[str, Any], report: FitReport | None = None) -> Any:
    """Adatta la risposta ai limiti dello schema che il template non esprime: taglia i testi oltre `maxLength` e le
    liste oltre `maxItems`, scarta le voci di una lista che non reggono lo schema (es. titolo null), e una lista
    `null` diventa vuota. Una chiave assente resta assente: la segnala il runner validando lo schema come sempre.
    `report` conta le voci scartate e tagliate."""
    report = report if report is not None else FitReport()
    kind = _type(schema)
    if kind == "array":
        if value is None and "null" not in (schema.get("type") or []):
            return []
        if not isinstance(value, list):
            return value
        items = schema.get("items") or {}
        fitted = [fit(v, items, report) for v in value]
        kept = [v for v in fitted if jsonschema.Draft202012Validator(items).is_valid(v)]
        limit = schema.get("maxItems", len(kept))
        report.received += len(value)
        report.dropped += len(fitted) - len(kept)
        report.cut += max(0, len(kept) - limit)
        return kept[:limit]
    if isinstance(value, dict):
        props = schema.get("properties") or {}
        return {k: fit(v, props[k], report) if k in props else v for k, v in value.items()}
    if isinstance(value, str) and "maxLength" in schema:
        return value[: schema["maxLength"]]
    return value


def _document(messages: list[dict[str, Any]]) -> tuple[Any, Any]:
    """Il testo da cui estrarre: il primo messaggio dell'utente. Se è il payload JSON di un ruolo con `testo`, solo
    quello (niente url né chiavi intorno), più il suo `previous_output` (pagine lunghe: ciò che le finestre prima
    hanno già estratto). I turni di correzione dopo non si mandano: NuExtract non conversa."""
    content = next((m.get("content") for m in messages if m.get("role") == "user"), "")
    if isinstance(content, str):
        try:
            payload = json.loads(content)
        except ValueError:
            return content, None
        if isinstance(payload, dict) and isinstance(payload.get("testo"), str):
            return payload["testo"], payload.get("previous_output")
    return content, None


class NuExtractProvider:
    def __init__(self, inner: OpenAICompatProvider) -> None:
        self._inner = inner
        self.name = inner.name
        self.is_local = inner.is_local
        self.accepts_images = inner.accepts_images  # Ollama serve anche i modelli con la visione (es. qwen3-vl)

    def complete(
        self, messages: list[dict[str, Any]], *, model: str, system: str | None = None,
        json_schema: dict[str, Any] | None = None, max_tokens: int = 4096,
    ) -> Completion:
        if not is_nuextract(model):
            return self._inner.complete(messages, model=model, system=system, json_schema=json_schema,
                                        max_tokens=max_tokens)
        if has_images(messages):  # NuExtract legge solo testo
            raise ProviderError("bad_request", "NuExtract non legge le immagini")
        msgs = [{"role": "template", "content": json.dumps(to_template(json_schema), ensure_ascii=False)}] \
            if json_schema else []
        if system:
            msgs.append({"role": "instructions", "content": system})
        document, previous = _document(messages)
        if previous:
            msgs.append({"role": "previous_output", "content": json.dumps(previous, ensure_ascii=False)})
        msgs.append({"role": "user", "content": document})
        out = self._inner.complete(msgs, model=model, max_tokens=max_tokens, extra={"reasoning_effort": "none"})
        if json_schema:
            try:
                raw = extract_json(out.text)
            except ValueError:
                return out  # JSON rotto: lo segnala il runner come output non valido
            report = FitReport()
            fitted = fit(raw, json_schema, report)
            out.adjusted = report.text()
            if not (report.received and report.dropped == report.received):
                out.text = json.dumps(fitted, ensure_ascii=False)
            # altrimenti resta la risposta grezza, non valida: c'erano voci e nessuna regge lo schema, quindi il
            # runner passa alla riserva invece di leggere una lista vuota come «nessun annuncio»
        return out

    def list_models(self) -> list[str]:
        return self._inner.list_models()
