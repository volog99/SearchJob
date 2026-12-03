"""Runner con NuExtract (spec estrazione locale §4, §6): istruzioni brevi, ruoli serviti, Ollama spento → riserva."""

import httpx

from searchjob.ai import roles as roles_mod
from searchjob.ai import runner
from searchjob.ai.providers.nuextract import NuExtractProvider, is_nuextract
from searchjob.ai.providers.openai_compat import OpenAICompatProvider
from tests.ai.test_runner_fallback import OK, _choose, _conn, _run, _setting, env  # noqa: F401  (fixture condivisa)
from tests.fakes.fake_nuextract import FakeNuExtractServer
from tests.fakes.fake_provider import FakeProvider

MODEL = "nuextract3-searchjob"
INSTRUCTIONS = "Estrai solo la risposta."


def _ollama(client: httpx.Client) -> NuExtractProvider:
    return NuExtractProvider(OpenAICompatProvider("http://localhost:11434/v1", None, is_local=True, name="ollama",
                                                  client=client))


def _down(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("Ollama spento", request=request)


def test_nuextract_gets_the_role_instructions_not_the_long_system(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    db = env["db"]
    skills = runner.ROLES_DIR / "prova" / "skills"
    skills.mkdir()
    (skills / "nuextract.md").write_text(INSTRUCTIONS, encoding="utf-8")
    pc = _conn(db, "pc", "ollama", kind="locale")
    _choose(db, pc, MODEL)
    server = FakeNuExtractServer([{"risposta": "ok"}])
    env["fakes"]["pc"] = _ollama(server.client())
    assert _run(env) == {"risposta": "ok"}
    messages = server.bodies[0]["messages"]
    assert messages == [{"role": "template", "content": '{"risposta": "verbatim-string"}'},
                        {"role": "instructions", "content": INSTRUCTIONS},
                        {"role": "user", "content": "annuncio"}]


def test_ollama_down_moves_to_next_model(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    db = env["db"]
    pc = _conn(db, "pc", "ollama", kind="locale")
    _conn(db, "personale", "anthropic")
    _choose(db, pc, MODEL)
    env["fakes"]["pc"] = _ollama(httpx.Client(transport=httpx.MockTransport(_down)))
    env["fakes"]["personale"] = FakeProvider([OK])
    assert _run(env) == {"risposta": "ok"}
    calls = env["fakes"]["personale"].calls
    assert len(calls) == 1 and "Sei un assistente di test." in (calls[0]["system"] or "")  # system normale
    row = _setting(db)
    assert row.reserve_model and not is_nuextract(row.reserve_model)
    assert "Impossibile raggiungere" in (row.reserve_reason or "")


def test_nuextract_only_in_the_chain_of_the_roles_it_serves(env) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    db = env["db"]
    _conn(db, "pc", "ollama", kind="locale")
    other = roles_mod.load_role("prova", runner.ROLES_DIR)
    assert not any(is_nuextract(model) for _, model in runner.model_chain(db, other))
    extractor = roles_mod.load_role("estrattore")
    assert any(is_nuextract(model) for _, model in runner.model_chain(db, extractor))
