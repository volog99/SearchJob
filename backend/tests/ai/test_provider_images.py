"""Immagini e provider (spec provider AI liberi §3, §8): ogni adattatore dichiara `accepts_images`; Anthropic
converte le parti `image_url` (formato OpenAI) nel blocco `image` dell'API Messages; l'abbonamento Claude e il
modello NuExtract non ricevono mai immagini."""

import base64
import json
from typing import Any

import httpx
import pytest

from searchjob.ai.providers.anthropic import AnthropicProvider
from searchjob.ai.providers.base import ProviderError
from searchjob.ai.providers.claude_cli import ClaudeCliProvider
from searchjob.ai.providers.nuextract import NuExtractProvider
from searchjob.ai.providers.openai_compat import OpenAICompatProvider
from tests.ai.test_provider_contract import SPECS, _provider_classes

JPEG = b"\xff\xd8finto-jpeg"
URL = "data:image/jpeg;base64," + base64.b64encode(JPEG).decode()
IMAGE_MSG = [{"role": "user", "content": [{"type": "text", "text": "{\"testo_ocr\": \"x\"}"},
                                          {"type": "image_url", "image_url": {"url": URL}}]}]
OPENAI_OK = {"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}], "model": "m",
             "usage": {"prompt_tokens": 1, "completion_tokens": 1}}


def _recording(reply: dict[str, Any]) -> tuple[httpx.Client, list[dict[str, Any]]]:
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json=reply)

    return httpx.Client(transport=httpx.MockTransport(handler)), bodies


def test_every_provider_declares_accepts_images() -> None:
    client, _ = _recording({})
    instances = {name: spec.make(client) for name, spec in SPECS.items()} | {"ClaudeCliProvider": ClaudeCliProvider()}
    assert set(instances) == _provider_classes()
    for name, provider in instances.items():
        assert isinstance(getattr(provider, "accepts_images", None), bool), name
    assert instances["ClaudeCliProvider"].accepts_images is False


def test_anthropic_converts_image_url_to_image_block() -> None:
    client, bodies = _recording({"content": [{"type": "text", "text": "{}"}], "model": "m",
                                 "usage": {"input_tokens": 1, "output_tokens": 1}})
    provider = AnthropicProvider("chiave-finta", client=client)
    assert provider.accepts_images is True
    provider.complete(IMAGE_MSG, model="claude-finto")
    parts = bodies[0]["messages"][0]["content"]
    assert parts[0] == {"type": "text", "text": "{\"testo_ocr\": \"x\"}"}
    assert parts[1] == {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                    "data": base64.b64encode(JPEG).decode()}}
    assert "image_url" not in json.dumps(bodies[0])
    assert IMAGE_MSG[0]["content"][1]["type"] == "image_url"  # il messaggio del chiamante non cambia


def test_anthropic_keeps_plain_text_messages_as_they_are() -> None:
    client, bodies = _recording({"content": [{"type": "text", "text": "{}"}], "model": "m",
                                 "usage": {"input_tokens": 1, "output_tokens": 1}})
    msgs = [{"role": "user", "content": "ciao"}, {"role": "assistant", "content": "{}"}]
    AnthropicProvider("chiave-finta", client=client).complete(msgs, model="claude-finto")
    assert bodies[0]["messages"] == msgs


def test_anthropic_refuses_an_image_that_is_not_inline() -> None:
    client, bodies = _recording({})
    msgs = [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "file:///etc/passwd"}}]}]
    with pytest.raises(ProviderError) as exc:
        AnthropicProvider("chiave-finta", client=client).complete(msgs, model="claude-finto")
    assert exc.value.kind == "bad_request" and bodies == []


def test_openai_compat_sends_image_url_unchanged() -> None:
    client, bodies = _recording(OPENAI_OK)
    provider = OpenAICompatProvider("http://finto.local/v1", "k", is_local=False, client=client)
    assert provider.accepts_images is True
    provider.complete(IMAGE_MSG, model="m")
    assert bodies[0]["messages"][0]["content"][1] == {"type": "image_url", "image_url": {"url": URL}}


def test_claude_subscription_refuses_images_without_starting_the_program(monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[Any] = []
    provider = ClaudeCliProvider()
    monkeypatch.setattr(provider, "_run", lambda *a: started.append(a))
    with pytest.raises(ProviderError) as exc:
        provider.complete(IMAGE_MSG, model="sonnet")
    assert exc.value.kind == "bad_request" and started == []


def test_nuextract_model_never_receives_images_but_ollama_vision_models_do() -> None:
    client, bodies = _recording(OPENAI_OK)
    provider = NuExtractProvider(OpenAICompatProvider("http://localhost:11434/v1", None, is_local=True,
                                                      name="ollama", client=client))
    assert provider.accepts_images is True  # l'adattatore di Ollama serve anche i modelli con la visione
    with pytest.raises(ProviderError) as exc:
        provider.complete(IMAGE_MSG, model="nuextract3-searchjob:latest")
    assert exc.value.kind == "bad_request" and bodies == []
    provider.complete(IMAGE_MSG, model="qwen3-vl:8b")
    assert bodies[0]["messages"][0]["content"][1]["type"] == "image_url"
