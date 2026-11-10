"""Riserva per ruolo quando il modello scelto non è disponibile (spec Selezione rapida §7.4)."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.ai.providers.base import ProviderError
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

ROLE_YAML = """
name: prova
requirements: {category: estrazione}
output_schema:
  type: object
  required: [risposta]
  properties: {risposta: {type: string}}
"""
OK = '{"risposta": "ok"}'


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, db: Session):  # type: ignore[no-untyped-def]
    role_dir = tmp_path / "prova"
    role_dir.mkdir()
    (role_dir / "role.yaml").write_text(ROLE_YAML, encoding="utf-8")
    (role_dir / "system.md").write_text("Sei un assistente di test.", encoding="utf-8")
    monkeypatch.setattr(runner, "ROLES_DIR", tmp_path)
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Prova")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    fakes: dict[str, FakeProvider] = {}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fakes[conn.label])
    yield {"profile": profile, "fakes": fakes, "db": db}
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()


def _conn(db: Session, label: str, provider: str, kind: str = "api") -> ProviderConnection:
    c = ProviderConnection(kind=kind, provider=provider, label=label)
    db.add(c)
    db.commit()
    db.refresh(c)
    return c


def _choose(db: Session, conn: ProviderConnection, model: str, fallback: str = "consigliato") -> None:
    db.add(RoleSetting(role="prova", mode="fisso", connection_id=conn.id, model=model, fallback=fallback))
    db.commit()


def _run(env):  # type: ignore[no-untyped-def]
    return runner.run_role("prova", {"testo": "annuncio"}, profile_id=env["profile"].id, session=env["db"])


def _setting(db: Session) -> RoleSetting:
    db.expire_all()
    return db.get(RoleSetting, "prova")  # type: ignore[return-value]


def test_default_fallback_uses_next_model_and_shows_reserve(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    cloud = _conn(db, "personale", "anthropic")
    _choose(db, cloud, "claude-opus-5-5")
    env["fakes"]["personale"] = FakeProvider([ProviderError("auth", "Chiave non valida"), OK])
    assert _run(env) == {"risposta": "ok"}
    row = _setting(db)
    assert row.reserve_model and row.reserve_model != "claude-opus-5-5"
    assert "Chiave non valida" in (row.reserve_reason or "") and row.reserve_since is not None
    env["fakes"]["personale"].responses = [OK]  # la chiave torna a funzionare: si torna al modello scelto
    _run(env)
    row = _setting(db)
    assert row.reserve_model is None and row.reserve_since is None


def test_budget_finished_goes_to_reserve(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    cloud = _conn(db, "personale", "anthropic")
    cloud.monthly_budget_eur = 0.0
    db.add(cloud)
    local = _conn(db, "pc", "ollama", kind="locale")
    _choose(db, cloud, "claude-opus-5-5")
    env["fakes"]["pc"] = FakeProvider([OK], is_local=True)
    _run(env)
    row = _setting(db)
    assert "budget" in (row.reserve_reason or "") and row.reserve_model in {m.id for m in runner.catalog_for(local)}


def test_reserve_since_kept_while_still_in_reserve(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    cloud = _conn(db, "personale", "anthropic")
    _choose(db, cloud, "claude-opus-5-5")
    since = datetime(2026, 11, 9, 8, 0, tzinfo=UTC)
    row = _setting(db)
    row.reserve_model, row.reserve_reason, row.reserve_since = "claude-sonnet-5-5", "vecchio motivo", since
    db.add(row)
    db.commit()
    env["fakes"]["personale"] = FakeProvider([ProviderError("auth", "Chiave non valida"), OK])
    _run(env)
    row = _setting(db)
    assert row.reserve_since is not None and row.reserve_since.replace(tzinfo=UTC) == since


def test_only_local_fallback_skips_cloud_reserve(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    cloud = _conn(db, "personale", "anthropic")
    _conn(db, "pc", "ollama", kind="locale")
    _choose(db, cloud, "claude-opus-5-5", fallback="solo_locali")
    env["fakes"]["personale"] = FakeProvider([ProviderError("unavailable", "servizio giù")])
    env["fakes"]["pc"] = FakeProvider([OK], is_local=True)
    _run(env)
    assert len(env["fakes"]["personale"].calls) == 1  # nessun altro modello cloud come riserva
    assert len(env["fakes"]["pc"].calls) == 1


def test_only_local_without_local_models_stops(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    cloud = _conn(db, "personale", "anthropic")
    _choose(db, cloud, "claude-opus-5-5", fallback="solo_locali")
    env["fakes"]["personale"] = FakeProvider([ProviderError("unavailable", "servizio giù")] * 5)
    with pytest.raises(runner.AllModelsFailed) as exc:
        _run(env)
    assert len(env["fakes"]["personale"].calls) == 1
    assert "Nessun modello locale" in str(exc.value)


def test_stop_fallback_fails_with_reason(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    cloud = _conn(db, "personale", "anthropic")
    _conn(db, "pc", "ollama", kind="locale")
    _choose(db, cloud, "claude-opus-5-5", fallback="fermati")
    env["fakes"]["personale"] = FakeProvider([ProviderError("auth", "Chiave non valida")] * 5)
    env["fakes"]["pc"] = FakeProvider([OK], is_local=True)
    with pytest.raises(runner.AllModelsFailed) as exc:
        _run(env)
    assert "Chiave non valida" in str(exc.value) and "riserva" in str(exc.value).lower()
    assert env["fakes"]["pc"].calls == []


def _choose_deleted_key(db: Session, fallback: str) -> None:
    """La chiave fissa è stata eliminata: la chiave esterna mette `connection_id` a NULL (SET NULL)."""
    gone = _conn(db, "vecchia", "anthropic")
    _choose(db, gone, "claude-opus-5-5", fallback)
    db.delete(gone)
    db.commit()


def test_only_local_with_deleted_key_never_goes_to_cloud(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    _conn(db, "personale", "anthropic")
    _conn(db, "pc", "ollama", kind="locale")
    _choose_deleted_key(db, "solo_locali")
    env["fakes"]["personale"] = FakeProvider([OK] * 5)
    env["fakes"]["pc"] = FakeProvider([OK], is_local=True)
    assert _run(env) == {"risposta": "ok"}
    assert env["fakes"]["personale"].calls == []  # privacy: niente cloud se la riserva è «solo locali»
    assert len(env["fakes"]["pc"].calls) == 1
    assert "chiave scelta" in (_setting(db).reserve_reason or "")  # in riserva, non «tornato al modello scelto»


def test_only_local_with_deleted_key_and_no_local_stops(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    _conn(db, "personale", "anthropic")
    _choose_deleted_key(db, "solo_locali")
    env["fakes"]["personale"] = FakeProvider([OK] * 5)
    with pytest.raises(runner.AllModelsFailed) as exc:
        _run(env)
    assert env["fakes"]["personale"].calls == [] and "Nessun modello locale" in str(exc.value)


def test_stop_with_deleted_key_stops_instead_of_using_recommended(env) -> None:  # type: ignore[no-untyped-def]
    db = env["db"]
    _conn(db, "personale", "anthropic")
    _choose_deleted_key(db, "fermati")
    env["fakes"]["personale"] = FakeProvider([OK] * 5)
    with pytest.raises(runner.AllModelsFailed) as exc:
        _run(env)
    assert env["fakes"]["personale"].calls == [] and "riserva" in str(exc.value).lower()
