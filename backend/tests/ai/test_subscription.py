"""Abbonamento Claude: uso personale del solo amministratore che lo attiva, privacy, costo 0."""

import json
import subprocess
import uuid
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai import subscription as sub
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.ai.providers import claude_cli
from searchjob.ai.roles import load_role
from searchjob.api.routes import keys as keys_route
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.profiles.models import Profile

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
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, db: Session) -> Generator[dict[str, Any]]:
    role_dir = tmp_path / "prova"
    role_dir.mkdir()
    (role_dir / "role.yaml").write_text(ROLE_YAML, encoding="utf-8")
    (role_dir / "system.md").write_text("Sei un assistente di test.", encoding="utf-8")
    monkeypatch.setattr(runner, "ROLES_DIR", tmp_path)
    monkeypatch.setattr(keys_route, "VERIFY_EVERY_S", 0.0)

    def wipe() -> None:
        for table in (AiCall, RoleSetting, ProviderConnection):
            db.exec(delete(table))  # type: ignore[call-overload]
        db.commit()

    wipe()
    admin = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    other = db.exec(select(User).where(User.email != settings.FIRST_SUPERUSER)).first()
    if other is None:
        other = User(email=f"altro-{uuid.uuid4().hex[:12]}@example.com", hashed_password="x")
        db.add(other)
        db.commit()
    yield {"db": db, "admin": admin, "other": other, "role": load_role("prova", tmp_path)}
    wipe()


def _sub_conn(db: Session, owner: uuid.UUID | None) -> ProviderConnection:
    conn = ProviderConnection(kind="abbonamento", provider=claude_cli.NAME, label="Abbonamento", owner_id=owner)
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return conn


def _providers(chain: list[tuple[ProviderConnection, str]]) -> set[str]:
    return {c.provider for c, _ in chain}


def test_router_never_picks_subscription_for_other_users(env: dict[str, Any]) -> None:
    db = env["db"]
    _sub_conn(db, env["admin"].id)
    assert claude_cli.NAME in _providers(runner.model_chain(db, env["role"], user_id=env["admin"].id))
    assert runner.model_chain(db, env["role"], user_id=env["other"].id) == []
    assert runner.model_chain(db, env["role"]) == []  # utente sconosciuto: mai


def test_subscription_without_owner_is_never_used(env: dict[str, Any]) -> None:
    _sub_conn(env["db"], None)  # campo vuoto: nessuno lo usa, niente errori
    assert runner.model_chain(env["db"], env["role"], user_id=env["admin"].id) == []


def _api_conn(db: Session) -> ProviderConnection:
    conn = ProviderConnection(kind="api", provider="anthropic", label="Chiave finta")
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return conn


def test_fixed_subscription_role_is_auto_for_other_users(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """RoleSetting vale per tutta l'istanza: per chi non possiede l'abbonamento il ruolo è «auto»."""
    from tests.fakes.fake_provider import FakeProvider

    db = env["db"]
    conn = _sub_conn(db, env["admin"].id)
    api = _api_conn(db)
    db.add(RoleSetting(role="prova", mode="fisso", connection_id=conn.id, model="sonnet", fallback="fermati"))
    db.commit()
    assert runner.model_chain(db, env["role"], user_id=env["admin"].id) == [(conn, "sonnet")]
    chain = runner.model_chain(db, env["role"], user_id=env["other"].id)
    assert chain and {c.id for c, _ in chain} == {api.id}  # «fermati» non vale per lui: riserva normale
    setting = db.get(RoleSetting, "prova")
    assert not runner.chosen_missing(db, setting, env["other"].id)
    profile = Profile(owner_id=env["other"].id, name="Prova")
    db.add(profile)
    db.commit()
    monkeypatch.setattr(runner, "provider_factory", lambda c: FakeProvider(['{"risposta": "ok"}']))
    assert runner.run_role("prova", {"testo": "x"}, profile_id=profile.id, session=db,
                           actor_id=env["other"].id) == {"risposta": "ok"}
    db.refresh(setting)
    assert setting.reserve_model is None and setting.reserve_since is None  # niente riserva segnata
    db.delete(profile)
    db.commit()


def test_actor_not_profile_owner_decides(env: dict[str, Any]) -> None:
    """Un superuser sul profilo di un altro resta sé stesso; in background vale il proprietario del profilo."""
    from searchjob.core.actor import set_actor

    db = env["db"]
    _sub_conn(db, env["admin"].id)
    profile = Profile(owner_id=env["admin"].id, name="Prova")
    db.add(profile)
    db.commit()
    assert runner.acting_user(db, profile.id) == env["admin"].id  # background: proprietario del profilo
    assert runner.acting_user(db, profile.id, env["other"].id) == env["other"].id
    set_actor(env["other"].id)  # richiesta in corso di un altro utente
    try:
        assert runner.acting_user(db, profile.id) == env["other"].id
        with pytest.raises(runner.AllModelsFailed):
            runner.run_role("prova", {"testo": "x"}, profile_id=profile.id, session=db)
    finally:
        set_actor(None)
    db.delete(profile)
    db.commit()


def test_system_search_status_counts_subscription_only_for_owner(env: dict[str, Any],
                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.catalog import system_search

    monkeypatch.setattr(system_search, "ROLE", "prova")  # il ruolo finto della cartella temporanea

    _sub_conn(env["db"], env["admin"].id)
    assert system_search.status(env["db"], env["admin"].id).ai_available
    assert not system_search.status(env["db"], env["other"].id).ai_available


def test_dashboard_keys_hide_other_admins_subscription(env: dict[str, Any]) -> None:
    from searchjob.dashboard.keys import key_summaries

    conn = _sub_conn(env["db"], env["admin"].id)
    assert conn.id in {k.id for k in key_summaries(env["db"], viewer=env["admin"].id)}
    assert conn.id not in {k.id for k in key_summaries(env["db"], viewer=env["other"].id)}


def test_delete_other_admins_subscription_is_404(
    env: dict[str, Any], client: TestClient, superuser_token_headers: dict[str, str],
) -> None:
    conn = _sub_conn(env["db"], env["other"].id)  # di un altro amministratore
    r = client.delete(f"{settings.API_V1_STR}/ai/connections/{conn.id}", headers=superuser_token_headers)
    assert r.status_code == 404
    env["db"].expire_all()
    assert env["db"].get(ProviderConnection, conn.id) is not None


def test_migration_0065_resets_bogus_subscription_kind() -> None:
    import importlib.util
    import sqlite3
    from contextlib import contextmanager

    path = Path(__file__).parents[2] / "searchjob/alembic/versions/0065_abbonamento_proprietario.py"
    spec = importlib.util.spec_from_file_location("mig0065", path)
    assert spec and spec.loader
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    sql: list[str] = []

    class FakeOp:
        @contextmanager
        def batch_alter_table(self, *a: Any, **k: Any) -> Generator[Any]:
            yield type("B", (), {"add_column": lambda *a, **k: None, "create_foreign_key": lambda *a, **k: None})()

        def execute(self, statement: str) -> None:
            sql.append(statement)

    mig.op = FakeOp()
    mig.upgrade()
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE provider_connection (provider TEXT, kind TEXT)")
    con.executemany("INSERT INTO provider_connection VALUES (?, ?)",
                    [("anthropic", "abbonamento"), (claude_cli.NAME, "abbonamento"), ("openai", "api")])
    for statement in sql:
        con.execute(statement)
    assert dict(con.execute("SELECT provider, kind FROM provider_connection")) == {
        "anthropic": "api", claude_cli.NAME: "abbonamento", "openai": "api"}


def test_current_user_dependency_sets_actor_for_sync_endpoints() -> None:
    """La dipendenza asincrona porta l'utente della richiesta fino all'endpoint sincrono (thread)."""
    from fastapi import FastAPI

    from searchjob.api.deps import CurrentUser, get_current_user
    from searchjob.core.actor import actor

    user = User(id=uuid.uuid4(), email="finto@example.com", hashed_password="x")
    app = FastAPI()

    @app.get("/chi")
    def who(_: CurrentUser) -> str:
        return str(actor())

    app.dependency_overrides[get_current_user] = lambda: user
    with TestClient(app) as c:
        assert c.get("/chi").json() == str(user.id)
    assert actor() is None  # nel test (nessuna richiesta) resta vuoto


def test_stdin_never_contains_profile_data(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db = env["db"]
    _sub_conn(db, env["admin"].id)
    profile = Profile(owner_id=env["admin"].id, name="Marco",
                      sheet={"basics": {"name": "Marco Bianchi", "email": "marco@esempio.it"}})
    db.add(profile)
    db.commit()
    seen: list[str] = []

    def fake_run(args: list[str], stdin: Any, timeout: float, cwd: str) -> subprocess.CompletedProcess[str]:
        seen.append(stdin)
        body = json.loads(stdin.rsplit("## Utente\n", 1)[1])
        out = {"is_error": False, "result": json.dumps({"risposta": body["testo"]}),
               "usage": {"input_tokens": 100, "output_tokens": 20}}
        return subprocess.CompletedProcess(args, 0, json.dumps(out), "")

    monkeypatch.setattr(runner, "provider_factory", runner.build_provider)
    monkeypatch.setattr(claude_cli.shutil, "which", lambda name: "/finto/claude")
    monkeypatch.setattr(claude_cli, "_execute", fake_run)
    result = runner.run_role("prova", {"testo": "Sono Marco Bianchi, scrivetemi a marco@esempio.it"},
                             profile_id=profile.id, session=db)
    assert seen and all("Bianchi" not in s and "marco@esempio.it" not in s for s in seen)
    assert "Marco Bianchi" in result["risposta"]  # ripristinato dopo la risposta
    call = db.exec(select(AiCall)).one()
    assert call.ok and call.cost_eur == 0
    db.delete(profile)
    db.commit()


def test_claim_rejects_unavailable_subscriptions() -> None:
    conn = ProviderConnection(kind="abbonamento", provider="codex_abbonamento", label="x")
    with pytest.raises(ValueError, match="termini d'uso incerti"):
        sub.claim(conn, uuid.uuid4())
    sneaky = ProviderConnection(kind="api", provider=claude_cli.NAME, label="x")  # tipo sbagliato nel corpo
    owner = uuid.uuid4()
    sub.claim(sneaky, owner)
    assert sneaky.kind == "abbonamento" and sneaky.owner_id == owner


def test_api_subscription_is_admin_only_and_hidden_to_others(
    env: dict[str, Any], client: TestClient, superuser_token_headers: dict[str, str],
    normal_user_token_headers: dict[str, str],
) -> None:
    keys_api = f"{settings.API_V1_STR}/keys"
    r = client.post(keys_api, headers=normal_user_token_headers, json={"service": claude_cli.NAME})
    assert r.status_code == 403
    r = client.post(keys_api, headers=superuser_token_headers, json={"service": "gemini_abbonamento"})
    assert r.status_code == 422
    r = client.post(keys_api, headers=superuser_token_headers, json={"service": claude_cli.NAME})
    assert r.status_code == 200, r.text
    assert r.json()["subscription"] is True and r.json()["terms"]
    conn = env["db"].exec(select(ProviderConnection)).one()
    env["db"].refresh(conn)
    assert conn.owner_id == env["admin"].id and conn.kind == "abbonamento" and conn.secret_name is None
    conns = client.get(f"{settings.API_V1_STR}/ai/connections", headers=normal_user_token_headers).json()
    assert conns == []
    admin_conns = client.get(f"{settings.API_V1_STR}/ai/connections", headers=superuser_token_headers).json()
    assert [c["provider"] for c in admin_conns] == [claude_cli.NAME]
    items = client.get(f"{settings.API_V1_STR}/catalog/servizi_chiave?limit=200",
                       headers=normal_user_token_headers).json()["items"]
    assert not any(i["id"].endswith("_abbonamento") for i in items)


def test_verify_saved_subscription_uses_version_and_minimal_call(
    env: dict[str, Any], client: TestClient, superuser_token_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from searchjob.ai import keycheck

    conn = _sub_conn(env["db"], env["admin"].id)
    calls: list[list[str]] = []

    def fake_run(args: list[str], stdin: Any, timeout: float, cwd: str) -> subprocess.CompletedProcess[str]:
        calls.append(args[1:2])
        out = json.dumps({"is_error": False, "result": "ok", "usage": {}}) if args[1] == "-p" else "2.5.0"
        return subprocess.CompletedProcess(args, 0, out, "")

    monkeypatch.setattr(keycheck, "make_provider", keycheck.build_check_provider)
    monkeypatch.setattr(claude_cli.shutil, "which", lambda name: "/finto/claude")
    monkeypatch.setattr(claude_cli, "_execute", fake_run)
    r = client.post(f"{settings.API_V1_STR}/keys/{conn.id}/verify", headers=superuser_token_headers)
    assert r.status_code == 200, r.text
    assert r.json()["ok"] is True
    assert calls == [["--version"], ["-p"]]
