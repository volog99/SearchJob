"""Costi AI (spec connettori §2.1): cache dei prompt, costi con i token di cache, JSON imposto con ripiego."""

import json

import httpx

from searchjob.ai.providers import anthropic as anth
from searchjob.ai.providers.anthropic import AnthropicProvider
from searchjob.ai.providers.schema_strict import strict_schema
from searchjob.ai.runner import priced_cost

OK = {"content": [{"type": "text", "text": "{}"}], "model": "claude-x",
      "usage": {"input_tokens": 10, "output_tokens": 3, "cache_creation_input_tokens": 100,
                "cache_read_input_tokens": 50}}


def _provider(seen: list[dict], status: int = 200) -> AnthropicProvider:
    def handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content)
        seen.append(body)
        if status != 200 and "output_config" in body:
            return httpx.Response(status, json={"error": {"message": "output_config non supportato"}})
        return httpx.Response(200, json=OK)

    return AnthropicProvider("sk-x", client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_system_is_a_cached_block_and_cache_usage_is_read() -> None:
    seen: list[dict] = []
    out = _provider(seen).complete([{"role": "user", "content": "ciao"}], model="claude-x", system="ruolo")
    assert seen[0]["system"] == [{"type": "text", "text": "ruolo", "cache_control": {"type": "ephemeral"}}]
    assert (out.usage.input_tokens, out.usage.cache_write_tokens, out.usage.cache_read_tokens) == (10, 100, 50)


def test_no_system_no_cache_block() -> None:
    seen: list[dict] = []
    _provider(seen).complete([{"role": "user", "content": "ciao"}], model="claude-x")
    assert "system" not in seen[0]


SCHEMA = {"type": "object", "required": ["fit"], "properties": {
    "fit": {"type": "integer", "minimum": 0, "maximum": 100},
    "pros": {"type": "array", "maxItems": 6, "items": {"type": "string", "minLength": 1}},
    "channel": {"type": ["string", "null"], "enum": ["email", "form", None]},
    "title": {"type": ["string", "null"]},
    "posting": {"type": "object", "properties": {"city": {"type": "string"}}}}}


def test_strict_schema_drops_unsupported_constraints() -> None:
    s = strict_schema(SCHEMA)
    assert s["additionalProperties"] is False and s["properties"]["posting"]["additionalProperties"] is False
    assert "minimum" not in s["properties"]["fit"] and "maximum" not in s["properties"]["fit"]
    assert "maxItems" not in s["properties"]["pros"] and "minLength" not in s["properties"]["pros"]["items"]
    assert s["properties"]["channel"] == {"enum": ["email", "form", None]}
    assert s["properties"]["title"] == {"anyOf": [{"type": "string"}, {"type": "null"}]}
    assert SCHEMA["properties"]["fit"]["minimum"] == 0  # l'originale (validazione locale) non cambia


def test_json_schema_is_sent_as_output_format() -> None:
    seen: list[dict] = []
    _provider(seen).complete([{"role": "user", "content": "x"}], model="claude-x", json_schema=SCHEMA)
    fmt = seen[0]["output_config"]["format"]
    assert fmt["type"] == "json_schema" and fmt["schema"] == strict_schema(SCHEMA)


def test_model_without_structured_outputs_falls_back_and_remembers() -> None:
    anth._NO_FORMAT.discard("claude-vecchio")
    seen: list[dict] = []
    p = _provider(seen, status=400)
    out = p.complete([{"role": "user", "content": "x"}], model="claude-vecchio", json_schema=SCHEMA)
    assert out.text == "{}" and "output_config" in seen[0] and "output_config" not in seen[1]
    p.complete([{"role": "user", "content": "x"}], model="claude-vecchio", json_schema=SCHEMA)
    assert "output_config" not in seen[2]  # ricordato: niente richiesta sprecata


def test_cost_counts_cache_writes_and_reads() -> None:
    plain = priced_cost("claude-opus-5-5", 1_000_000, 0)
    assert round(priced_cost("claude-opus-5-5", 0, 0, cache_write=1_000_000), 6) == round(plain * 1.25, 6)
    assert round(priced_cost("claude-opus-5-5", 0, 0, cache_read=1_000_000), 6) == round(plain * 0.05, 6)
    assert round(priced_cost("claude-haiku-5-5", 0, 0, cache_read=1_000_000), 6) == round(
        priced_cost("claude-haiku-5-5", 1_000_000, 0) * 0.1, 6)
