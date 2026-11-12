import json

import httpx
import pytest

from searchjob.ai.providers.anthropic import AnthropicProvider
from searchjob.ai.providers.base import ProviderError
from searchjob.ai.providers.openai_compat import OpenAICompatProvider


def _client(handler) -> httpx.Client:  # type: ignore[no-untyped-def]
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_anthropic_maps_429_to_rate_limit() -> None:
    p = AnthropicProvider("sk-x", client=_client(lambda r: httpx.Response(429, json={"error": {}})))
    with pytest.raises(ProviderError) as exc:
        p.complete([{"role": "user", "content": "ciao"}], model="claude-x")
    assert exc.value.kind == "rate_limit"


def test_anthropic_parses_text_and_usage_and_sends_system() -> None:
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.content))
        seen["key"] = req.headers["x-api-key"]
        return httpx.Response(200, json={
            "content": [{"type": "text", "text": "ciao!"}],
            "usage": {"input_tokens": 10, "output_tokens": 3}, "model": "claude-x"})

    out = AnthropicProvider("sk-x", client=_client(handler)).complete(
        [{"role": "user", "content": "ciao"}], model="claude-x", system="sei utile")
    assert out.text == "ciao!" and out.usage.input_tokens == 10 and out.usage.output_tokens == 3
    assert seen["system"][0]["text"] == "sei utile" and seen["key"] == "sk-x"


def test_openai_compat_parses_usage() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        assert req.url.path.endswith("/chat/completions")
        return httpx.Response(200, json={
            "choices": [{"message": {"content": '{"a":1}'}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 2}, "model": "gpt-x"})

    p = OpenAICompatProvider("https://api.example.com/v1", "k", is_local=False, client=_client(handler))
    out = p.complete([{"role": "user", "content": "x"}], model="gpt-x", json_schema={"type": "object"})
    assert out.text == '{"a":1}' and out.usage.input_tokens == 7 and out.usage.output_tokens == 2


def test_openai_compat_401_is_auth_and_503_unavailable() -> None:
    for code, kind in [(401, "auth"), (503, "unavailable"), (400, "bad_request")]:
        p = OpenAICompatProvider("http://x/v1", None, is_local=True,
                                 client=_client(lambda r, c=code: httpx.Response(c, json={})))
        with pytest.raises(ProviderError) as exc:
            p.complete([{"role": "user", "content": "x"}], model="m")
        assert exc.value.kind == kind


def test_connection_error_is_unavailable() -> None:
    def handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("giù")

    p = OpenAICompatProvider("http://localhost:11434/v1", None, is_local=True, client=_client(handler))
    with pytest.raises(ProviderError) as exc:
        p.complete([{"role": "user", "content": "x"}], model="m")
    assert exc.value.kind == "unavailable"


def test_list_models_openai_compat() -> None:
    p = OpenAICompatProvider("http://x/v1", None, is_local=True, client=_client(
        lambda r: httpx.Response(200, json={"data": [{"id": "qwen3:14b"}, {"id": "llama3"}]})))
    assert p.list_models() == ["qwen3:14b", "llama3"]


@pytest.mark.parametrize(("reason", "cut"), [("max_tokens", True), ("end_turn", False), (None, False)])
def test_anthropic_reports_truncation(reason: str | None, cut: bool) -> None:
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.content))
        return httpx.Response(200, json={"content": [{"type": "text", "text": '{"a":'}],
                                         "stop_reason": reason, "usage": {}})

    out = AnthropicProvider("sk-x", client=_client(handler)).complete(
        [{"role": "user", "content": "x"}], model="claude-x", max_tokens=9000)
    assert out.truncated is cut and seen["max_tokens"] == 9000


@pytest.mark.parametrize(("reason", "cut"), [("length", True), ("stop", False), (None, False)])
def test_openai_compat_reports_truncation(reason: str | None, cut: bool) -> None:
    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": "{"}, "finish_reason": reason}]})

    p = OpenAICompatProvider("https://api.example.com/v1", "k", is_local=False, client=_client(handler))
    assert p.complete([{"role": "user", "content": "x"}], model="gpt-x").truncated is cut


def _raise(exc: Exception):  # type: ignore[no-untyped-def]
    def handler(_req: httpx.Request) -> httpx.Response:
        raise exc
    return handler


@pytest.mark.parametrize(("handler", "models_too"), [
    (lambda r: httpx.Response(200, text="<html>non json</html>"), True),
    (lambda r: httpx.Response(200, json=["elenco", "non oggetto"]), True),
    (lambda r: httpx.Response(200, json={"content": "testo", "choices": "x", "usage": [1]}), False),
    (lambda r: httpx.Response(200, json={"content": [None], "choices": [None], "usage": {"input_tokens": "x"}}), False),
    (_raise(httpx.TooManyRedirects("troppi")), True),
    (_raise(httpx.DecodingError("gzip rotto")), True),
])
@pytest.mark.parametrize("make", [
    lambda c: AnthropicProvider("k", client=c),
    lambda c: OpenAICompatProvider("http://x/v1", "k", is_local=False, client=c),
])
def test_malformed_response_is_provider_error(handler, models_too, make) -> None:  # type: ignore[no-untyped-def]
    """B5: ogni risposta illeggibile diventa ProviderError, così il runner passa al modello successivo."""
    p = make(_client(handler))
    with pytest.raises(ProviderError):
        p.complete([{"role": "user", "content": "x"}], model="m")
    if models_too:
        with pytest.raises(ProviderError):
            p.list_models()


@pytest.mark.parametrize("body", [{"data": [{"nome": "senza id"}]}, {"data": "x"}, ["x"]])
def test_list_models_malformed_is_provider_error(body) -> None:  # type: ignore[no-untyped-def]
    p = OpenAICompatProvider("http://x/v1", None, is_local=True, client=_client(lambda r: httpx.Response(200, json=body)))
    with pytest.raises(ProviderError):
        p.list_models()
