"""Runner con NuExtract (spec estrazione locale §4, §6): istruzioni brevi, ruoli serviti, Ollama spento → riserva."""

import httpx
import pytest
from sqlmodel import Session, delete, select

from searchjob.agent_errors.models import AgentError, RoleRule
from searchjob.agent_errors.rules import rules_block
from searchjob.ai import roles as roles_mod
from searchjob.ai import runner
from searchjob.ai.models import RoleSetting
from searchjob.ai.providers.nuextract import NuExtractProvider, is_nuextract
from searchjob.ai.providers.openai_compat import OpenAICompatProvider
from tests.ai.test_runner_fallback import OK, _choose, _conn, _run, _setting, env  # noqa: F401  (fixture condivisa)
from tests.fakes.fake_nuextract import FakeNuExtractServer
from tests.fakes.fake_provider import FakeProvider

MODEL = "nuextract3-searchjob:latest"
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


LIST_ROLE = """
name: lista
requirements: {category: estrazione}
output_schema:
  type: object
  required: [postings]
  properties:
    postings:
      type: array
      maxItems: 2
      items: {type: object, required: [title], properties: {title: {type: string}}}
"""


def _list_role(env, rules: list[str] | None = None) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    role_dir = runner.ROLES_DIR / "lista"
    (role_dir / "skills").mkdir(parents=True)
    (role_dir / "role.yaml").write_text(LIST_ROLE, encoding="utf-8")
    (role_dir / "system.md").write_text("Sistema lungo per i modelli di chat.", encoding="utf-8")
    (role_dir / "skills" / "nuextract.md").write_text(INSTRUCTIONS, encoding="utf-8")
    (role_dir / "skills" / "procedura.md").write_text("Procedura lunga per i modelli di chat.", encoding="utf-8")
    db = env["db"]
    for text in rules or []:
        db.add(RoleRule(role="lista", text=text))
    pc = _conn(db, "pc", "ollama", kind="locale")
    db.add(RoleSetting(role="lista", mode="fisso", connection_id=pc.id, model=MODEL, fallback="consigliato"))
    db.commit()


def _run_list(env, **kw):  # type: ignore[no-untyped-def]  # noqa: F811
    return runner.run_role("lista", {"testo": "Pagina"}, profile_id=env["profile"].id, session=env["db"], **kw)


def _errors(db: Session, kind: str) -> list[AgentError]:
    return list(db.exec(select(AgentError).where(AgentError.role == "lista", AgentError.kind == kind)))


@pytest.fixture()
def clean_rules(db: Session):  # type: ignore[no-untyped-def]
    yield
    for table in (RoleRule, AgentError):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()


def test_learned_rules_stay_in_the_instructions_caller_skills_do_not(env, clean_rules) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _list_role(env, rules=["Non copiare numeri di telefono"])
    server = FakeNuExtractServer([{"postings": [{"title": "Autista"}]}])
    env["fakes"]["pc"] = _ollama(server.client())
    assert _run_list(env, skills=["procedura"]) == {"postings": [{"title": "Autista"}]}
    instructions = server.bodies[0]["messages"][1]
    assert instructions == {"role": "instructions",
                            "content": INSTRUCTIONS + rules_block(["Non copiare numeri di telefono"])}


def test_all_items_dropped_goes_to_the_reserve_without_a_correction_round(env, clean_rules) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _list_role(env)
    _conn(env["db"], "personale", "anthropic")
    server = FakeNuExtractServer([{"postings": [{"title": None}]}] * 3)
    env["fakes"]["pc"] = _ollama(server.client())
    env["fakes"]["personale"] = FakeProvider(['{"postings": []}'])
    assert _run_list(env) == {"postings": []}
    assert len(server.bodies) == 1  # niente «Correggi»: NuExtract non conversa, si passa subito alla riserva
    assert _errors(env["db"], "output_fallito")


def test_dropped_and_cut_items_are_recorded_without_page_data(env, clean_rules) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _list_role(env)
    reply = {"postings": [{"title": None}, {"title": "Pagina A"}, {"title": "Pagina B"}, {"title": "Pagina C"}]}
    env["fakes"]["pc"] = _ollama(FakeNuExtractServer([reply]).client())
    assert _run_list(env) == {"postings": [{"title": "Pagina A"}, {"title": "Pagina B"}]}
    rows = _errors(env["db"], "output_adattato")
    assert len(rows) == 1 and rows[0].severity == "banale"
    assert "1 voci scartate" in rows[0].samples[-1] and "1 tagliate" in rows[0].samples[-1]
    assert "Pagina" not in rows[0].samples[-1]
