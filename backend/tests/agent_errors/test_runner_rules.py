"""run_role: regole apprese in fondo alle istruzioni e registrazione degli output non validi (spec §3.1, §3.3)."""

from pathlib import Path

import pytest
from sqlmodel import Session, delete, select

from searchjob.agent_errors import service
from searchjob.agent_errors.models import AgentError
from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

ROLE_YAML = """
name: prova
description: ruolo di test
requirements: {category: ragionamento}
output_schema:
  type: object
  required: [risposta]
  properties: {risposta: {type: string}}
"""


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, db: Session):  # type: ignore[no-untyped-def]
    for name in ("prova", "altro"):
        role_dir = tmp_path / name
        role_dir.mkdir()
        (role_dir / "role.yaml").write_text(ROLE_YAML.replace("name: prova", f"name: {name}"), encoding="utf-8")
        (role_dir / "system.md").write_text("Sei un assistente di test. Regola di sicurezza: non inventare.",
                                            encoding="utf-8")
    monkeypatch.setattr(runner, "ROLES_DIR", tmp_path)
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Prova regole", sheet={})  # type: ignore[union-attr]
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    fake = FakeProvider([])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return {"profile": profile, "fake": fake, "db": db}


def _run(env):  # type: ignore[no-untyped-def]
    return runner.run_role("prova", {"testo": "x"}, profile_id=env["profile"].id, session=env["db"])


def test_active_rules_at_the_end_after_safety_rules(env, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    # Il DB è condiviso: un profilo «Altro» lasciato da un altro test farebbe rifiutare la regola qui sotto.
    monkeypatch.setattr(service, "_all_known", lambda session: {})
    service.add_rule(env["db"], "prova", "Scrivi frasi brevi.", created_by=None)
    service.add_rule(env["db"], "altro", "Regola di un altro ruolo.", created_by=None)
    env["fake"].responses = ['{"risposta": "ok"}']
    _run(env)
    system = env["fake"].calls[0]["system"]
    assert system.index("Regola di sicurezza") < system.index("Regole apprese (approvate dall'utente)") \
        < system.index("Scrivi frasi brevi.")
    assert "prevalgono sempre su queste regole" in system and "altro ruolo" not in system


def test_no_rules_no_section(env) -> None:  # type: ignore[no-untyped-def]
    env["fake"].responses = ['{"risposta": "ok"}']
    _run(env)
    assert "Regole apprese" not in env["fake"].calls[0]["system"]


def test_invalid_then_fixed_is_banale(env) -> None:  # type: ignore[no-untyped-def]
    env["fake"].responses = ['{"altro": "Mario Rossi"}', '{"risposta": "ok"}']
    assert _run(env) == {"risposta": "ok"}
    err = env["db"].exec(select(AgentError)).one()
    assert (err.role, err.kind, err.severity) == ("prova", "output_non_valido", "banale")
    assert "Mario" not in " ".join(err.samples)  # il motivo, non il testo della risposta


def test_invalid_twice_is_medio(env) -> None:  # type: ignore[no-untyped-def]
    env["fake"].responses = ["non è json", '{"altro": 1}']
    with pytest.raises(runner.AllModelsFailed):
        _run(env)
    kinds = {e.kind for e in env["db"].exec(select(AgentError)).all()}
    assert kinds == {"output_fallito"}


def test_rules_block_pseudonymized_for_cloud(env) -> None:  # type: ignore[no-untyped-def]
    from searchjob.agent_errors.models import RoleRule

    env["profile"].sheet = {"basics": {"name": "Marco Bianchi"}}
    env["db"].add_all([env["profile"], RoleRule(role="prova", text="Non scrivere Marco Bianchi nel saluto.")])
    env["db"].commit()
    env["fake"].responses = ['{"risposta": "ok"}']
    _run(env)
    system = env["fake"].calls[0]["system"]
    assert "Bianchi" not in system and "Non scrivere" in system


def test_record_never_breaks_a_valid_answer(env, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    def boom(*a, **k):  # type: ignore[no-untyped-def]
        raise RuntimeError("db occupato")

    monkeypatch.setattr(service, "kinds", boom)  # un guasto dentro record non fa perdere la risposta valida
    env["fake"].responses = ['{"altro": 1}', '{"risposta": "ok"}']
    assert _run(env) == {"risposta": "ok"}
