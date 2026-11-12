import json
import uuid
from pathlib import Path

import pytest
from sqlmodel import Session, delete

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.ai.providers.base import ProviderError
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

ROLE_YAML = """
name: prova
description: ruolo di test
requirements: {category: estrazione}
output_schema:
  type: object
  required: [risposta]
  properties: {risposta: {type: string}}
"""


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, db: Session):  # type: ignore[no-untyped-def]
    role_dir = tmp_path / "prova"
    role_dir.mkdir()
    (role_dir / "role.yaml").write_text(ROLE_YAML)
    (role_dir / "system.md").write_text("Sei un assistente di test.")
    monkeypatch.setattr(runner, "ROLES_DIR", tmp_path)
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(__import__("sqlmodel").select(User)).first()
    profile = Profile(owner_id=owner.id, name="Marco",  # type: ignore[union-attr]
                      sheet={"basics": {"name": "Marco Bianchi", "email": "marco@esempio.it"}})
    db.add(profile)
    db.commit()
    fakes: dict[str, FakeProvider] = {}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fakes[conn.label])
    return {"profile": profile, "fakes": fakes, "db": db}


def _conn(db: Session, label: str, provider: str = "anthropic", budget: float | None = None) -> ProviderConnection:
    c = ProviderConnection(kind="api", provider=provider, label=label, monthly_budget_eur=budget)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


def _run(env, payload=None):  # type: ignore[no-untyped-def]
    return runner.run_role("prova", payload or {"testo": "Sono Marco Bianchi, scrivetemi a marco@esempio.it"},
                           profile_id=env["profile"].id, session=env["db"])


def test_cloud_provider_never_receives_known_pii(env) -> None:  # type: ignore[no-untyped-def]
    _conn(env["db"], "cloud")
    env["fakes"]["cloud"] = FakeProvider(['{"risposta": "Ciao <NOME_1>"}'])
    out = _run(env)
    sent = json.dumps(env["fakes"]["cloud"].calls)
    assert "Marco" not in sent and "Bianchi" not in sent and "marco@esempio.it" not in sent
    assert out == {"risposta": "Ciao Marco Bianchi"}  # <NOME_1> = nome completo noto


def test_local_provider_receives_raw_text(env) -> None:  # type: ignore[no-untyped-def]
    _conn(env["db"], "locale", provider="ollama")
    env["fakes"]["locale"] = FakeProvider(['{"risposta": "ok"}'], is_local=True)
    _run(env)
    assert "Marco Bianchi" in json.dumps(env["fakes"]["locale"].calls)


def test_invalid_json_retried_once_then_next_model(env) -> None:  # type: ignore[no-untyped-def]
    _conn(env["db"], "a")
    env["fakes"]["a"] = FakeProvider(["non json", '{"altro": 1}', '{"risposta": "mai"}'])
    out = runner.run_role("prova", {"testo": "x"}, profile_id=env["profile"].id, session=env["db"])
    assert len(env["fakes"]["a"].calls) >= 2
    assert out == {"risposta": "mai"} or len(env["fakes"]["a"].calls) == 2


def test_rate_limit_falls_back_to_next_model(env) -> None:  # type: ignore[no-untyped-def]
    _conn(env["db"], "primo")
    _conn(env["db"], "secondo", provider="openai")
    env["fakes"]["primo"] = FakeProvider([ProviderError("rate_limit")] * 5)
    env["fakes"]["secondo"] = FakeProvider(['{"risposta": "dal secondo"}'] * 5)
    assert _run(env) == {"risposta": "dal secondo"}


def test_budget_exceeded_skips_connection(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    caro = _conn(db, "caro", budget=1.0)
    _conn(db, "altro", provider="openai")
    db.add(AiCall(role="prova", model="x", connection_id=caro.id, input_tokens=0, output_tokens=0, cost_eur=2.0, ok=True))
    db.commit()
    env["fakes"]["caro"] = FakeProvider(['{"risposta": "no"}'] * 5)
    env["fakes"]["altro"] = FakeProvider(['{"risposta": "si"}'] * 5)
    assert _run(env) == {"risposta": "si"}
    assert env["fakes"]["caro"].calls == []


def test_all_failed_raises_with_reasons(env) -> None:  # type: ignore[no-untyped-def]
    _conn(env["db"], "giù")
    env["fakes"]["giù"] = FakeProvider([ProviderError("unavailable", "servizio giù")] * 10)
    with pytest.raises(runner.AllModelsFailed) as exc:
        _run(env)
    assert "servizio giù" in str(exc.value)


def test_no_connections_raises_clear_message(env) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(runner.AllModelsFailed) as exc:
        _run(env)
    assert "Nessun provider" in str(exc.value)


def test_aicall_recorded_with_cost(env) -> None:  # type: ignore[no-untyped-def]
    _conn(env["db"], "cloud")
    env["fakes"]["cloud"] = FakeProvider(['{"risposta": "ok"}'])
    _run(env)
    calls = env["db"].exec(__import__("sqlmodel").select(AiCall)).all()
    assert len(calls) == 1 and calls[0].ok and calls[0].cost_eur > 0 and calls[0].input_tokens == 100


def test_fixed_role_setting_used_first(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    _conn(db, "a")
    b = _conn(db, "b", provider="openai")
    db.add(RoleSetting(role="prova", mode="fisso", connection_id=b.id, model="gpt-5-mini"))
    db.commit()
    env["fakes"]["a"] = FakeProvider(['{"risposta": "a"}'] * 3)
    env["fakes"]["b"] = FakeProvider(['{"risposta": "b"}'] * 3)
    assert _run(env) == {"risposta": "b"}
    assert env["fakes"]["b"].calls[0]["model"] == "gpt-5-mini"


def test_unknown_profile_id_still_pseudonymizes_patterns(env) -> None:  # type: ignore[no-untyped-def]
    _conn(env["db"], "cloud")
    env["fakes"]["cloud"] = FakeProvider(['{"risposta": "ok"}'])
    runner.run_role("prova", {"testo": "scrivi a x@y.it"}, profile_id=uuid.uuid4(), session=env["db"])
    assert "x@y.it" not in json.dumps(env["fakes"]["cloud"].calls)


def test_model_chain_is_linear_with_many_connections(env) -> None:  # type: ignore[no-untyped-def]
    """Errore n. 136: la catena era cubica (confronti pydantic in liste): con molte chiavi il worker si bloccava."""
    import time

    from searchjob.ai.roles import load_role

    db = env["db"]
    for i in range(120):
        _conn(db, f"chiave {i}", provider="openai")
    start = time.monotonic()
    chain = runner.model_chain(db, load_role("prova", runner.ROLES_DIR))
    assert time.monotonic() - start < 2
    assert len(chain) == len({(c.id, m) for c, m in chain})  # nessun doppione
    assert chain[0][1] == chain[1][1]  # stesso modello migliore, una chiave dopo l'altra


def test_aicall_records_cache_tokens_and_cheaper_cost(env) -> None:  # type: ignore[no-untyped-def]
    from searchjob.ai.providers.base import Completion, Usage

    _conn(env["db"], "cloud")
    env["fakes"]["cloud"] = FakeProvider(['{"risposta": "ok"}'])
    _run(env)
    full = env["db"].exec(__import__("sqlmodel").select(AiCall)).one()
    env["db"].delete(full)
    env["db"].commit()
    env["fakes"]["cloud"] = FakeProvider([Completion('{"risposta": "ok"}', Usage(10, 50, 0, 90), "x")])
    _run(env)
    cached = env["db"].exec(__import__("sqlmodel").select(AiCall)).one()
    assert cached.input_tokens == 100 and cached.cache_read_tokens == 90 and cached.cache_write_tokens == 0
    assert 0 < cached.cost_eur < full.cost_eur  # stessi 100 token di input, 90 letti dalla cache
