"""Contratto dei provider AI (stabilizzazione S4): ogni provider passa gli stessi controlli con una rete finta.

Un provider nuovo in `searchjob/ai/providers/` (una classe con `complete` e `list_models`) aggiunge qui il suo
costruttore e le risposte valide del suo servizio; senza il test fallisce. Un'esenzione va in `EXEMPT` con il
motivo. Controlli: `name` e `is_local`; risposta valida → `Completion` con testo, uso e troncamento; 401/403 →
«auth», 429 → «rate_limit», 5xx e rete giù → «unavailable», 400 → «bad_request», risposta illeggibile →
`ProviderError` (mai un'eccezione qualsiasi, così il runner passa al modello successivo); `list_models` uguale.
I casi limite di un singolo provider restano in `test_providers.py`.
"""

import importlib
import inspect
import json
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx
import pytest

import searchjob.ai.providers as providers_pkg
from searchjob.ai.providers.anthropic import AnthropicProvider
from searchjob.ai.providers.base import Completion, ProviderError
from searchjob.ai.providers.nuextract import NuExtractProvider
from searchjob.ai.providers.openai_compat import OpenAICompatProvider

Handler = Callable[[httpx.Request], httpx.Response]


@dataclass(frozen=True)
class Spec:
    make: Callable[[httpx.Client], Any]
    reply: Callable[[str, bool], dict[str, Any]]  # testo, troncata → corpo JSON di una risposta valida
    models: dict[str, Any]
    model: str = "modello-finto"  # modello chiesto: NuExtract cambia formato solo per i suoi modelli


def _openai_reply(text: str, cut: bool) -> dict[str, Any]:
    return {"choices": [{"message": {"content": text}, "finish_reason": "length" if cut else "stop"}],
            "model": "modello-finto", "usage": {"prompt_tokens": 3, "completion_tokens": 2}}


SPECS: dict[str, Spec] = {
    "AnthropicProvider": Spec(
        lambda c: AnthropicProvider("chiave-finta", client=c),
        lambda text, cut: {"content": [{"type": "text", "text": text}], "model": "modello-finto",
                           "usage": {"input_tokens": 3, "output_tokens": 2},
                           "stop_reason": "max_tokens" if cut else "end_turn"},
        {"data": [{"id": "modello-finto"}]}),
    "OpenAICompatProvider": Spec(
        lambda c: OpenAICompatProvider("http://finto.local/v1", "chiave-finta", is_local=False, client=c),
        _openai_reply, {"data": [{"id": "modello-finto"}]}),
    "NuExtractProvider": Spec(
        lambda c: NuExtractProvider(OpenAICompatProvider("http://localhost:11434/v1", None, is_local=True,
                                                         name="ollama", client=c)),
        _openai_reply, {"data": [{"id": "modello-finto"}]}, model="nuextract3-searchjob"),
}

EXEMPT = {
    "ClaudeCliProvider": "non usa HTTP: lancia il programma `claude` in un sottoprocesso, quindi una rete finta "
                         "non lo raggiunge. La stessa mappatura degli errori (accesso scaduto → auth, limite → "
                         "rate_limit, programma assente o tempo scaduto → unavailable) è in test_claude_cli.py "
                         "con un processo finto.",
}


def _provider_classes() -> set[str]:
    """Classi provider definite nel pacchetto (chi ha `complete` e `list_models`), cercate nei file."""
    found = set()
    for info in pkgutil.iter_modules(providers_pkg.__path__):
        module = importlib.import_module(f"{providers_pkg.__name__}.{info.name}")
        for name, cls in inspect.getmembers(module, inspect.isclass):
            if (cls.__module__ == module.__name__ and hasattr(cls, "complete") and hasattr(cls, "list_models")
                    and not getattr(cls, "_is_protocol", False)):  # `Provider` è l'interfaccia, non un provider
                found.add(name)
    return found


def test_every_provider_has_a_contract_case() -> None:
    classes = _provider_classes()
    missing = classes - set(SPECS) - set(EXEMPT)
    assert not missing, f"Provider senza caso nel test di contratto: {sorted(missing)} (aggiungi uno Spec o un'esenzione)"
    assert not (set(SPECS) | set(EXEMPT)) - classes, "caso per un provider che non esiste più"
    assert all(reason.strip() for reason in EXEMPT.values())


def _client(handler: Handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _json(body: Any, status: int = 200) -> Handler:
    return lambda request: httpx.Response(status, text=json.dumps(body))


def _down(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("rete finta giù", request=request)


ALL = [pytest.param(spec, id=name) for name, spec in SPECS.items()]
MESSAGES = [{"role": "user", "content": "ciao"}]


@pytest.mark.parametrize("spec", ALL)
def test_identity(spec: Spec) -> None:
    provider = spec.make(_client(_json({})))
    assert isinstance(provider.name, str) and provider.name.strip()
    assert isinstance(provider.is_local, bool)


@pytest.mark.parametrize("spec", ALL)
@pytest.mark.parametrize("cut", [False, True])
def test_valid_reply_is_a_completion(spec: Spec, cut: bool) -> None:
    provider = spec.make(_client(_json(spec.reply("risposta finta", cut))))
    for schema in (None, {"type": "object", "properties": {"a": {"type": "string"}}}):
        out = provider.complete(MESSAGES, model=spec.model, system="Sei un aiuto.", json_schema=schema)
        assert isinstance(out, Completion) and out.text == "risposta finta" and out.model == "modello-finto"
        assert out.usage.prompt_tokens == 3 and out.usage.output_tokens == 2
        assert out.truncated is cut
    assert spec.make(_client(_json(spec.models))).list_models() == ["modello-finto"]


@pytest.mark.parametrize("spec", ALL)
@pytest.mark.parametrize(("handler", "kind"), [
    (_json({"error": {}}, 401), "auth"),
    (_json({"error": {}}, 403), "auth"),
    (_json({"error": {}}, 429), "rate_limit"),
    (_json({"error": {}}, 500), "unavailable"),
    (_json({"error": {}}, 503), "unavailable"),
    (_json({"error": {}}, 400), "bad_request"),
    (_down, "unavailable"),
    (lambda r: httpx.Response(200, text="<html>non json</html>"), "unavailable"),
    (_json(["non", "un", "oggetto"]), "unavailable"),
])
def test_errors_become_provider_error(spec: Spec, handler: Handler, kind: str) -> None:
    provider = spec.make(_client(handler))
    with pytest.raises(ProviderError) as exc:
        provider.complete(MESSAGES, model=spec.model)
    assert exc.value.kind == kind
    with pytest.raises(ProviderError) as exc:
        provider.list_models()
    assert exc.value.kind == kind
