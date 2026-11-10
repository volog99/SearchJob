"""Limite di token per ruolo, risposte troncate e livello forzato dal chiamante."""

import uuid
from pathlib import Path

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.catalog import load_catalog
from searchjob.ai.models import AiCall, AiSettings, ProviderConnection, RoleSetting
from searchjob.ai.providers.base import Completion, Usage
from searchjob.ai.recommend import RoleRequirements, recommend
from searchjob.ai.roles import load_role
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

ROLE_YAML = """
name: lungo
description: ruolo di test con risposta lunga
requirements: {{category: ragionamento}}
{extra}
output_schema:
  type: object
  required: [risposta]
  properties: {{risposta: {{type: string}}}}
"""
OK = '{"risposta": "ok"}'


def _cut(text: str = '{"risposta": "a met') -> Completion:
    return Completion(text, Usage(100, 4096), "fake-model", truncated=True)


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, db: Session):  # type: ignore[no-untyped-def]
    def make(extra: str = "") -> None:
        role_dir = tmp_path / "lungo"
        role_dir.mkdir(exist_ok=True)
        (role_dir / "role.yaml").write_text(ROLE_YAML.format(extra=extra), encoding="utf-8")
        (role_dir / "system.md").write_text("Sei un assistente di test.", encoding="utf-8")

    monkeypatch.setattr(runner, "ROLES_DIR", tmp_path)
    for table in (AiCall, RoleSetting, ProviderConnection, AiSettings):
        db.exec(delete(table))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Prova", sheet={})  # type: ignore[union-attr]
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    fake = FakeProvider([])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    yield {"profile": profile, "fake": fake, "db": db, "make": make}
    db.exec(delete(AiSettings))  # type: ignore[call-overload]  (il livello non resta agli altri test)
    db.commit()


def _run(env, **kwargs):  # type: ignore[no-untyped-def]
    return runner.run_role("lungo", {"testo": "x"}, profile_id=env["profile"].id, session=env["db"], **kwargs)


def test_role_yaml_max_tokens_default_and_custom(env) -> None:  # type: ignore[no-untyped-def]
    env["make"]()
    assert load_role("lungo", runner.ROLES_DIR).max_tokens == 4096
    env["make"]("max_tokens: 12000")
    assert load_role("lungo", runner.ROLES_DIR).max_tokens == 12000


def test_max_tokens_from_role_passed_to_provider(env) -> None:  # type: ignore[no-untyped-def]
    env["make"]("max_tokens: 8192")
    env["fake"].responses = [OK]
    assert _run(env) == {"risposta": "ok"}
    assert env["fake"].calls[0]["max_tokens"] == 8192


def test_truncated_answer_retried_once_with_double_limit(env) -> None:  # type: ignore[no-untyped-def]
    env["make"]("max_tokens: 4096")
    env["fake"].responses = [_cut(), OK]
    assert _run(env) == {"risposta": "ok"}
    assert [c["max_tokens"] for c in env["fake"].calls] == [4096, 8192]
    assert "troncat" in (env["db"].exec(select(AiCall).where(AiCall.ok == False)).first().error or "")  # noqa: E712


def test_truncated_twice_raises_clear_error_without_loop(env) -> None:  # type: ignore[no-untyped-def]
    env["make"]("max_tokens: 4096")
    env["fake"].responses = [_cut()] * 10
    with pytest.raises(runner.ResponseTruncated) as info:
        _run(env)
    assert len(env["fake"].calls) == 2  # un solo nuovo tentativo, nessun ciclo, nessun altro modello
    assert "troncata" in str(info.value) and isinstance(info.value, runner.AllModelsFailed)


def test_retry_limit_has_a_cap(env) -> None:  # type: ignore[no-untyped-def]
    env["make"](f"max_tokens: {runner.MAX_TOKENS_CAP}")
    env["fake"].responses = [_cut()] * 3
    with pytest.raises(runner.ResponseTruncated):
        _run(env)
    assert [c["max_tokens"] for c in env["fake"].calls] == [runner.MAX_TOKENS_CAP]


def test_level_override_uses_cheaper_model(env) -> None:  # type: ignore[no-untyped-def]
    env["make"]()
    env["db"].add(AiSettings(id=1, level="qualita"))
    env["db"].commit()
    anthropic = [m for m in load_catalog() if m.provider == "anthropic"]
    req = RoleRequirements(category="ragionamento")
    cheap, best = recommend(req, anthropic, "economico").best, recommend(req, anthropic, "qualita").best
    assert cheap is not None and best is not None and cheap.id != best.id
    env["fake"].responses = [OK, OK]
    _run(env)
    _run(env, level="economico")
    assert [c["model"] for c in env["fake"].calls] == [best.id, cheap.id]


def test_unknown_profile_and_empty_payload_do_not_break(env) -> None:  # type: ignore[no-untyped-def]
    env["make"]("max_tokens: 2048")
    env["fake"].responses = [OK]
    assert runner.run_role("lungo", {}, profile_id=uuid.uuid4(), session=env["db"]) == {"risposta": "ok"}
