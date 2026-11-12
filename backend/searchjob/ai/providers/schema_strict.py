"""Schema per gli structured outputs di Anthropic (`output_config.format`): l'API non accetta vincoli numerici, di
lunghezza o di numero di elementi e vuole `additionalProperties: false` su ogni oggetto. I vincoli tolti restano nella
validazione locale con lo schema originale (runner), che non viene mai modificato."""

from typing import Any

_DROP = {"minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf", "minLength", "maxLength",
         "pattern", "minItems", "maxItems", "uniqueItems", "minProperties", "maxProperties"}


def strict_schema(schema: Any) -> Any:
    if isinstance(schema, list):
        return [strict_schema(s) for s in schema]
    if not isinstance(schema, dict):
        return schema
    out = {k: strict_schema(v) for k, v in schema.items() if k not in _DROP}
    kind = out.get("type")
    if isinstance(kind, list):  # unione di tipi: con un enum basta l'enum, altrimenti anyOf
        del out["type"]
        if "enum" not in out:
            out["anyOf"] = [{"type": t} for t in kind]
    if out.get("type") == "object" or "properties" in out:
        out["additionalProperties"] = False
    return out
