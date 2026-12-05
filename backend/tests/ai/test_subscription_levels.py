"""Livelli di qualità con l'abbonamento (tappa D6): i modelli costano 0 €, quindi si scelgono per «consumo».
Gli automatismi: controlli del profilo → haiku, lettera automatica → sonnet; «qualita» e il modello fisso vincono."""

import json
from collections.abc import Iterator

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.catalog import load_catalog
from searchjob.ai.models import AiCall, AiSettings, ProviderConnection, RoleSetting
from searchjob.ai.providers import claude_cli
from searchjob.ai.recommend import recommend
from searchjob.ai.roles import load_role
from searchjob.applications import profile_letter as pl
from searchjob.checks import rules
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import get_settings
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {"name": "Marco Bianchi"}, "work": [{"name": "Logistica Nord", "position": "Carrellista"}]}
ANSWER = json.dumps({"findings": [], "paragraphs": ["Gentili responsabili,", "lavoro come carrellista."]})
CATEGORIES = ["estrazione", "ragionamento", "scrittura", "codice"]


def _models(*providers: str) -> list:  # type: ignore[type-arg]
    return [m for m in load_catalog() if m.provider in providers and not m.roles]


@pytest.mark.parametrize("category", CATEGORIES)
@pytest.mark.parametrize(("level", "expected"), [("economico", "haiku"), ("bilanciato", "sonnet"),
                                                 ("qualita", "opus")])
def test_levels_pick_a_different_subscription_model(category: str, level: str, expected: str) -> None:
    spec = load_role("revisore", runner.ROLES_DIR).requirements.model_copy(update={"category": category})
    rec = recommend(spec, _models("claude_abbonamento"), level)  # type: ignore[arg-type]
    assert rec.best and rec.best.id == expected
    if level == "economico":
        assert {rec.value.id, rec.free.id} == {"haiku"}  # type: ignore[union-attr]
        assert rec.reason.endswith("gratuito")


@pytest.mark.parametrize(("level", "expected"), [("economico", "claude-haiku-5-5"), ("bilanciato", "claude-opus-5-5"),
                                                 ("qualita", "claude-opus-5-5")])
def test_api_key_choices_do_not_change(level: str, expected: str) -> None:
    spec = load_role("revisore", runner.ROLES_DIR).requirements
    rec = recommend(spec, _models("anthropic"), level, subscription_level="bilanciato")  # type: ignore[arg-type]
    assert rec.best and rec.best.id == expected


@pytest.mark.parametrize("level", ["economico", "bilanciato", "qualita"])
def test_subscription_still_comes_before_paid_keys_and_local_models(level: str) -> None:
    spec = load_role("revisore", runner.ROLES_DIR).requirements
    rec = recommend(spec, _models("anthropic", "ollama", "claude_abbonamento"), level)  # type: ignore[arg-type]
    assert rec.best and rec.best.provider == "claude_abbonamento"


def test_consumption_is_not_a_price_and_is_not_published() -> None:
    subs = _models("claude_abbonamento")
    assert all(m.price_in == 0 and m.price_out == 0 and m.usage is not None for m in subs)
    assert "usage" not in subs[0].model_dump()


@pytest.fixture()
def env(db: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Profile, ProviderConnection, FakeProvider]]:
    def wipe() -> None:
        for table in (ProviderConnection, AiCall, AiSettings, RoleSetting, pl.ProfileLetter):
            db.exec(delete(table))  # type: ignore[call-overload]
        db.commit()

    wipe()
    owner = db.exec(select(User).where(User.is_superuser)).first()
    assert owner
    profile = Profile(owner_id=owner.id, name="Livelli", sheet=SHEET)
    conn = ProviderConnection(kind="abbonamento", provider=claude_cli.NAME, label="Abbonamento", owner_id=owner.id)
    db.add_all([profile, conn])
    db.commit()
    db.refresh(profile)
    db.refresh(conn)
    fake = FakeProvider([ANSWER] * 5)
    monkeypatch.setattr(runner, "provider_factory", lambda _conn: fake)
    yield profile, conn, fake
    wipe()
    db.delete(profile)
    db.commit()


def _level(db: Session, level: str) -> None:
    db.add(AiSettings(id=1, level=level))
    db.commit()


def test_economico_chain_keeps_opus_last(db: Session, env) -> None:  # type: ignore[no-untyped-def]
    profile, _, _ = env
    _level(db, "economico")
    spec = load_role("revisore", runner.ROLES_DIR)
    chain = [m for _, m in runner.model_chain(db, spec, user_id=profile.owner_id)]
    assert chain == ["haiku", "sonnet", "opus"]


@pytest.mark.parametrize("level", [None, "economico", "qualita"])  # di forma: sempre il modello leggero
def test_profile_checks_task_model_and_automatic_flag(db: Session, env, level: str | None) -> None:  # type: ignore[no-untyped-def]
    profile, _, fake = env
    if level:
        _level(db, level)
    rules.run_checks_task({"profile_id": str(profile.id)})
    assert [c["model"] for c in fake.calls] == ["haiku"]
    assert [c.auto for c in db.exec(select(AiCall)).all()] == [True]


@pytest.mark.parametrize(("level", "expected"), [(None, "sonnet"), ("economico", "sonnet"), ("qualita", "opus")])
def test_automatic_letter_model(db: Session, env, level: str | None, expected: str) -> None:  # type: ignore[no-untyped-def]
    profile, _, fake = env
    if level:
        _level(db, level)
    assert pl.run_refresh({"profile_id": str(profile.id)}) == {"lettera": "generata"}
    assert [c["model"] for c in fake.calls] == [expected]


@pytest.mark.parametrize(("role", "job"), [("revisore", rules.run_checks_task), ("copywriter", pl.run_refresh)])
def test_model_fixed_by_the_user_always_wins(db: Session, env, role, job) -> None:  # type: ignore[no-untyped-def]
    profile, conn, fake = env
    db.add(RoleSetting(role=role, mode="fisso", connection_id=conn.id, model="opus"))
    db.commit()
    job({"profile_id": str(profile.id)})
    assert [c["model"] for c in fake.calls] == ["opus"]


def test_checks_task_on_an_empty_profile_calls_nothing(db: Session, env) -> None:  # type: ignore[no-untyped-def]
    profile, _, fake = env
    profile.sheet = {}
    db.add(profile)
    db.commit()
    assert rules.run_checks_task({"profile_id": str(profile.id)}) == {"new": 0}
    assert fake.calls == []


def test_qualita_reserve_goes_from_the_best_down(db: Session, env) -> None:  # type: ignore[no-untyped-def]
    profile, _, _ = env
    _level(db, "qualita")
    spec = load_role("revisore", runner.ROLES_DIR)
    assert [m for _, m in runner.model_chain(db, spec, user_id=profile.owner_id)] == ["opus", "sonnet", "haiku"]


def test_checks_task_at_zero_cap_keeps_only_the_checks_without_ai(db: Session, env) -> None:  # type: ignore[no-untyped-def]
    profile, _, fake = env
    profile.sheet = {"attestati": [{"nome": "Sicurezza", "scadenza": "2020-01-01"}]} | {"work": SHEET["work"]}
    app = get_settings(db)
    before = app.auto_ai_monthly_cap_eur
    app.auto_ai_monthly_cap_eur = 0.0
    db.add_all([profile, app])
    db.commit()
    try:
        assert rules.run_checks_task({"profile_id": str(profile.id)}) == {"new": 1}
        assert fake.calls == []
    finally:
        app.auto_ai_monthly_cap_eur = before
        db.add(app)
        db.commit()
