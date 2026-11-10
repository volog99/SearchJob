"""Con una sola chiave (DeepSeek, Mistral o OpenRouter) ogni ruolo deve trovare un modello adatto."""

import uuid
from pathlib import Path

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.catalog import load_catalog
from searchjob.ai.models import AiCall, AiSettings, ProviderConnection, RoleSetting
from searchjob.ai.roles import ROLES_DIR, load_role
from searchjob.catalog.files import load_yaml
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

ROLES = sorted(p.name for p in ROLES_DIR.iterdir() if (p / "role.yaml").exists() and not p.name.startswith("_"))
SINGLE = ["deepseek", "mistral", "openrouter"]


@pytest.fixture()
def only(db: Session):  # type: ignore[no-untyped-def]
    def connect(provider: str) -> ProviderConnection:
        conn = ProviderConnection(kind="api", provider=provider, label=provider)
        db.add(conn)
        db.commit()
        return conn

    for table in (AiCall, RoleSetting, ProviderConnection, AiSettings):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    yield connect
    for table in (AiCall, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()


def test_every_cloud_provider_in_providers_yaml_has_models() -> None:
    cloud = {pid for pid, p in load_yaml("providers.yaml").items() if (p or {}).get("tipo") == "api"}
    assert cloud - {m.provider for m in load_catalog()} == set()


@pytest.mark.parametrize("provider", SINGLE)
def test_single_key_finds_a_model_for_every_role(provider: str, only, db: Session) -> None:  # type: ignore[no-untyped-def]
    only(provider)
    for name in ROLES:
        chain = runner.model_chain(db, load_role(name, ROLES_DIR))
        assert chain, f"{provider}: nessun modello per il ruolo {name}"
        assert {conn.provider for conn, _ in chain} == {provider}


def test_deepseek_only_runs_role_with_fake_provider(only, db: Session, monkeypatch: pytest.MonkeyPatch,
                                                    tmp_path: Path) -> None:
    role_dir = tmp_path / "prova"
    role_dir.mkdir()
    (role_dir / "role.yaml").write_text(
        "name: prova\ndescription: ruolo di test\nrequirements: {category: scrittura}\noutput_schema:\n"
        "  type: object\n  required: [risposta]\n  properties: {risposta: {type: string}}\n", encoding="utf-8")
    (role_dir / "system.md").write_text("Sei un assistente di test.", encoding="utf-8")
    monkeypatch.setattr(runner, "ROLES_DIR", tmp_path)
    only("deepseek")
    owner = db.exec(select(User)).first()
    profile = Profile(id=uuid.uuid4(), owner_id=owner.id, name="Prova", sheet={})  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    fake = FakeProvider(['{"risposta": "ok"}'])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    assert runner.run_role("prova", {"testo": "x"}, profile_id=profile.id, session=db) == {"risposta": "ok"}
    deepseek_ids = {m.id for m in load_catalog() if m.provider == "deepseek"}
    assert fake.calls[0]["model"] in deepseek_ids
