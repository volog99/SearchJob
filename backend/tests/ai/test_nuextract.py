"""Provider NuExtract (spec estrazione locale §4, §6): template dallo schema, ruoli dei messaggi, risposta adattata."""

import json

import jsonschema
import pytest

from searchjob.ai import roles as roles_mod
from searchjob.ai.catalog import ModelInfo, load_catalog
from searchjob.ai.keycheck import offers_for, would_use
from searchjob.ai.models import ProviderConnection
from searchjob.ai.providers.nuextract import (
    NuExtractProvider,
    fit,
    is_nuextract,
    to_template,
)
from searchjob.ai.providers.openai_compat import OpenAICompatProvider
from searchjob.ai.runner import build_provider, catalog_for
from tests.fakes.fake_nuextract import FakeNuExtractServer

MODEL = "nuextract3-searchjob:latest"
SCHEMA = roles_mod.load_role("estrattore").output_schema


def _provider(server: FakeNuExtractServer) -> NuExtractProvider:
    return NuExtractProvider(OpenAICompatProvider("http://localhost:11434/v1", None, is_local=True, name="ollama",
                                                  client=server.client()))


def _payload(text: str) -> list[dict]:
    return [{"role": "user", "content": json.dumps({"url": "https://agenzia.example/offerte", "testo": text})}]


def test_is_nuextract_by_model_id() -> None:
    assert is_nuextract("nuextract3-searchjob") and is_nuextract("numind/NuExtract3:q4_k_m")
    assert not is_nuextract("qwen3:14b") and not is_nuextract("")


def test_estrattore_schema_becomes_a_list_template() -> None:
    assert to_template(SCHEMA) == {"postings": [{
        "title": "verbatim-string", "company": "verbatim-string", "location": "verbatim-string",
        "description": "verbatim-string", "url": "verbatim-string", "apply_email": "verbatim-string"}],
        # T9: requisiti d'accesso dei bandi, facoltativi (skill `requisiti_bando`)
        "requisiti": [{"tipo": ["titolo", "eta", "cittadinanza", "albo", "patente", "lingua", "esperienza",
                                "abilitazione"], "valore": "verbatim-string"}]}


def test_template_types_follow_the_schema() -> None:
    schema = {"type": "object", "properties": {
        "email": {"type": "string", "format": "email"}, "giorno": {"type": ["string", "null"], "format": "date"},
        "quando": {"type": "string", "format": "date-time"}, "anni": {"type": "integer"}, "ral": {"type": "number"},
        "tipo": {"type": "string", "enum": ["a", "b"]}, "tag": {"type": "array", "items": {"type": "string"}},
        "sede": {"type": "object", "properties": {"citta": {"type": "string"}}}}}
    assert to_template(schema) == {
        "email": "email", "giorno": "date", "quando": "date-time", "anni": "integer", "ral": "number",
        "tipo": ["a", "b"], "tag": ["verbatim-string"], "sede": {"citta": "verbatim-string"}}


def test_nuextract_request_uses_template_instructions_and_only_the_text() -> None:
    server = FakeNuExtractServer([{"postings": [{"title": "Magazziniere", "company": None, "location": "Novi Ligure",
                                                 "description": None, "url": None, "apply_email": None}]}])
    out = _provider(server).complete(_payload("Magazziniere Novi Ligure"), model=MODEL,
                                     system="Estrai solo annunci veri.", json_schema=SCHEMA, max_tokens=8192)
    body = server.bodies[0]
    assert [m["role"] for m in body["messages"]] == ["template", "instructions", "user"]
    assert json.loads(body["messages"][0]["content"]) == to_template(SCHEMA)
    assert body["messages"][1]["content"] == "Estrai solo annunci veri."
    assert body["messages"][2]["content"] == "Magazziniere Novi Ligure"  # niente url né JSON intorno
    assert body["reasoning_effort"] == "none" and body["max_tokens"] == 8192 and body["model"] == MODEL
    assert "response_format" not in body
    assert json.loads(out.text)["postings"][0]["title"] == "Magazziniere"
    assert out.usage.prompt_tokens == 120 and out.usage.output_tokens == 60


def test_without_instructions_no_instructions_message() -> None:
    server = FakeNuExtractServer([{"postings": []}])
    _provider(server).complete(_payload("niente"), model=MODEL, system=None, json_schema=SCHEMA)
    assert [m["role"] for m in server.bodies[0]["messages"]] == ["template", "user"]


def test_correction_turns_are_not_sent_as_document() -> None:
    """Il nuovo tentativo del runner aggiunge assistant e «Correggi»: NuExtract non conversa, riceve la pagina."""
    server = FakeNuExtractServer([{"postings": []}])
    messages = _payload("Testo della pagina") + [{"role": "assistant", "content": "{rotto"},
                                                 {"role": "user", "content": "Output non valido. Correggi."}]
    _provider(server).complete(messages, model=MODEL, system="x", json_schema=SCHEMA)
    users = [m for m in server.bodies[0]["messages"] if m["role"] == "user"]
    assert users == [{"role": "user", "content": "Testo della pagina"}]


def test_other_models_on_ollama_are_unchanged() -> None:
    server = FakeNuExtractServer(['{"risposta": "ok"}'])
    _provider(server).complete([{"role": "user", "content": "ciao"}], model="qwen3:14b", system="Sei un aiuto.",
                               json_schema={"type": "object"})
    body = server.bodies[0]
    assert [m["role"] for m in body["messages"]] == ["system", "user"]
    assert body["response_format"] == {"type": "json_object"} and "reasoning_effort" not in body


def test_reply_is_fitted_to_the_schema() -> None:
    """Il template non porta i limiti dello schema: troppi annunci, testi lunghi e titoli vuoti si sistemano qui."""
    item = {"title": "Autista", "company": None, "location": "Mantova", "description": "x" * 3000,
            "url": None, "apply_email": None}
    reply = {"postings": [{**item, "title": None}] + [dict(item, title=f"Autista {i}") for i in range(25)]}
    out = _provider(FakeNuExtractServer([reply])).complete(_payload("testo"), model=MODEL, json_schema=SCHEMA)
    result = json.loads(out.text)
    jsonschema.validate(result, SCHEMA)
    assert len(result["postings"]) == 20 and result["postings"][0]["title"] == "Autista 0"
    assert len(result["postings"][0]["description"]) == 1500


def test_fit_missing_list_becomes_empty_and_broken_json_is_left_to_the_runner() -> None:
    assert fit({"postings": None}, SCHEMA) == {"postings": []}
    out = _provider(FakeNuExtractServer(["non è json"])).complete(_payload("t"), model=MODEL, json_schema=SCHEMA)
    assert out.text == "non è json"  # il runner lo tratta come output non valido


def test_plain_text_user_message_is_the_document() -> None:
    server = FakeNuExtractServer([{"postings": []}])
    _provider(server).complete([{"role": "user", "content": "solo testo"}], model=MODEL, json_schema=SCHEMA)
    assert server.bodies[0]["messages"][-1]["content"] == "solo testo"


@pytest.mark.parametrize(("provider", "wrapped"), [("ollama", True), ("lmstudio", False), ("openai", False)])
def test_factory_wraps_only_ollama(provider: str, wrapped: bool) -> None:
    built = build_provider(ProviderConnection(kind="api", provider=provider, label="prova"))
    assert isinstance(built, NuExtractProvider) is wrapped


def test_model_serves_only_the_roles_it_declares() -> None:
    anyone = ModelInfo(id="generico", provider="ollama", quality={})
    extractor = ModelInfo(id="specializzato", provider="ollama", quality={}, roles=["estrattore"])
    assert anyone.serves("redattore_cv") and anyone.serves("estrattore")
    assert extractor.serves("estrattore") and not extractor.serves("redattore_cv")


def test_catalog_entry_is_the_ollama_model_with_its_tag_for_the_extractor_only() -> None:
    entry = next(m for m in load_catalog() if is_nuextract(m.id))
    assert entry.id == "nuextract3-searchjob:latest"  # come lo elenca Ollama: la «Verifica» lo riconosce
    assert entry.provider == "ollama" and entry.local and entry.price_out == 0 and entry.roles == ["estrattore"]
    assert offers_for([entry.id])[0]["in_catalog"] is True


def test_nuextract_only_on_ollama_connections() -> None:
    def ids(provider: str) -> list[str]:
        return [m.id for m in catalog_for(ProviderConnection(kind="locale", provider=provider, label="pc"))]
    assert any(is_nuextract(i) for i in ids("ollama"))
    assert not any(is_nuextract(i) for i in ids("lmstudio"))  # senza l'adattatore il formato sarebbe sbagliato
    assert "qwen3:14b" in ids("lmstudio")  # gli altri modelli locali restano


def test_would_use_offers_nuextract_only_to_the_extractor() -> None:
    rows = {r["role"]: r["model"] for r in would_use(["nuextract3-searchjob:latest"], "economico")}
    label = roles_mod.load_role("estrattore").label
    assert rows[label] == "nuextract3-searchjob:latest"
    assert all(model is None for role, model in rows.items() if role != label)


def test_dropped_and_cut_items_are_reported() -> None:
    item = {"title": "Autista", "company": None, "location": None, "description": None, "url": None,
            "apply_email": None}
    reply = {"postings": [{**item, "title": None}] + [dict(item, title=f"Autista {i}") for i in range(25)]}
    out = _provider(FakeNuExtractServer([reply])).complete(_payload("t"), model=MODEL, json_schema=SCHEMA)
    assert out.adjusted == "1 voci scartate (campi obbligatori mancanti), 5 tagliate oltre il limite"
    clean = _provider(FakeNuExtractServer([{"postings": [item]}])).complete(_payload("t"), model=MODEL,
                                                                          json_schema=SCHEMA)
    assert clean.adjusted == ""


def test_all_items_dropped_is_an_invalid_reply() -> None:
    """Se c'erano voci e nessuna regge lo schema, resta la risposta grezza: il runner la scarta e passa alla
    riserva, invece di prendere una lista vuota per «nessun annuncio nella pagina»."""
    reply = {"postings": [{"title": None}, {"title": None}]}
    out = _provider(FakeNuExtractServer([reply])).complete(_payload("t"), model=MODEL, json_schema=SCHEMA)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(json.loads(out.text), SCHEMA)
    assert out.adjusted == "2 voci scartate (campi obbligatori mancanti)"
    empty = _provider(FakeNuExtractServer([{"postings": []}])).complete(_payload("t"), model=MODEL,
                                                                      json_schema=SCHEMA)
    assert json.loads(empty.text) == {"postings": []} and empty.adjusted == ""  # pagina senza annunci: valida


def test_extractor_has_short_nuextract_instructions() -> None:
    text = roles_mod.load_role("estrattore").skills["nuextract"]
    assert 0 < len(text) < 1200


def test_previous_output_goes_in_its_own_message_before_the_text() -> None:
    """Pagine lunghe: dalla seconda finestra il payload porta `previous_output`, che NuExtract riceve nel suo ruolo."""
    server = FakeNuExtractServer([{"postings": []}])
    before = {"postings": [{"title": "Saldatore", "company": None, "location": "Lodi", "description": None,
                            "url": None, "apply_email": None}]}
    content = json.dumps({"url": "https://agenzia.example/offerte", "testo": "seconda parte",
                          "previous_output": before})
    _provider(server).complete([{"role": "user", "content": content}], model=MODEL, system="x", json_schema=SCHEMA)
    messages = server.bodies[0]["messages"]
    assert [m["role"] for m in messages] == ["template", "instructions", "previous_output", "user"]
    assert json.loads(messages[2]["content"]) == before
    assert messages[3]["content"] == "seconda parte"


def test_first_window_has_no_previous_output() -> None:
    server = FakeNuExtractServer([{"postings": []}])
    _provider(server).complete(_payload("prima parte"), model=MODEL, system=None, json_schema=SCHEMA)
    assert "previous_output" not in [m["role"] for m in server.bodies[0]["messages"]]
