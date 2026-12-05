"""Scelta iniziale del provider per le funzioni oggi solo locali (spec Provider AI liberi §6, §8, §9)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, col, delete, select

from searchjob.ai import configs, first_choice, first_choice_view, runner
from searchjob.ai.models import (
    AiCall,
    AiSettings,
    ProviderConnection,
    RoleConfig,
    RoleSetting,
)
from searchjob.ai.providers.base import ProviderError
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

URL = f"{settings.API_V1_STR}/ai"


def _wipe(db: Session) -> None:
    db.exec(delete(Notification).where(col(Notification.kind) == first_choice_view.KIND))  # type: ignore[call-overload]
    for table in (AiCall, RoleSetting, RoleConfig, ProviderConnection, AiSettings):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()


@pytest.fixture(autouse=True)
def clean(db: Session):  # type: ignore[no-untyped-def]
    _wipe(db)
    yield
    _wipe(db)


def _conn(client: TestClient, h: dict[str, str], provider: str = "anthropic", label: str = "Personale") -> str:
    kind = "locale" if provider == "ollama" else "api"
    return client.post(f"{URL}/connections", json={"kind": kind, "provider": provider, "label": label},
                       headers=h).json()["id"]


def _choices(client: TestClient, h: dict[str, str]) -> dict[str, dict]:
    r = client.get(f"{URL}/first-choice", headers=h)
    assert r.status_code == 200
    return {c["role"]: c for c in r.json()}


def _row(db: Session, role: str) -> RoleSetting | None:
    db.expire_all()
    return db.get(RoleSetting, role)


# --- stato: «da scegliere» = chosen_at vuoto -------------------------------------------------------------------

def test_freed_roles_are_photo_reader_and_extractor() -> None:
    assert first_choice.FREED_ROLES == ("lettore_foto", "estrattore")


def test_pending_without_any_setting_and_still_local(db: Session) -> None:
    assert first_choice.pending(db) == ["lettore_foto", "estrattore"]
    assert first_choice.still_local(db, "lettore_foto") and first_choice.still_local(db, "estrattore")
    assert not first_choice.still_local(db, "valutatore")  # gli altri ruoli non cambiano


def test_setting_created_by_reserve_is_still_pending(db: Session) -> None:
    """`reserve.mark` crea il `RoleSetting` da solo: «da scegliere» resta `chosen_at IS NULL`, non la riga assente."""
    db.add(RoleSetting(role="lettore_foto", reserve_model="qwen3-vl:8b"))
    db.commit()
    assert "lettore_foto" in first_choice.pending(db) and first_choice.still_local(db, "lettore_foto")


def test_chosen_role_is_no_longer_pending(db: Session) -> None:
    db.add(RoleSetting(role="estrattore", chosen_at=datetime.now(UTC)))
    db.commit()
    assert first_choice.pending(db) == ["lettore_foto"]
    assert not first_choice.still_local(db, "estrattore")


# --- GET /ai/first-choice ---------------------------------------------------------------------------------------

def test_empty_without_providers(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    assert _choices(client, superuser_token_headers) == {}


def test_options_local_and_cloud_with_vision_for_photo_reader(client: TestClient,
                                                              superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    local = _conn(client, h, "ollama", "PC")
    _conn(client, h, "anthropic", "Personale")
    out = _choices(client, h)
    assert set(out) == {"lettore_foto", "estrattore"}
    photo = out["lettore_foto"]
    assert photo["chosen"] is False and photo["label"] and photo["functions"]
    models = {o["model"] for o in photo["options"]}
    assert "qwen3-vl:8b" in models and "claude-sonnet-5-5" in models
    assert "llama3.1:8b" not in models  # niente visione: non legge le foto
    assert photo["recommended"]["local"] is True and photo["recommended"]["connection_id"] == local
    assert photo["options"][0]["local"] is True  # prima i modelli sul PC
    assert any(not o["local"] for o in out["estrattore"]["options"])


def test_recommended_is_cloud_without_local_models(client: TestClient,
                                                   superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    _conn(client, h, "anthropic")
    rec = _choices(client, h)["estrattore"]["recommended"]
    assert rec is not None and rec["local"] is False


def test_normal_user_sees_nothing(client: TestClient, superuser_token_headers: dict[str, str],
                                  normal_user_token_headers: dict[str, str]) -> None:
    _conn(client, superuser_token_headers, "ollama", "PC")
    assert _choices(client, normal_user_token_headers) == {}
    r = client.put(f"{URL}/roles/lettore_foto", json={"mode": "auto"}, headers=normal_user_token_headers)
    assert r.status_code == 403


# --- PUT /roles/{role}: la scelta si ricorda --------------------------------------------------------------------

def test_local_choice_records_chosen_at_and_only_local_reserve(client: TestClient, db: Session,
                                                               superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    local = _conn(client, h, "ollama", "PC")
    r = client.put(f"{URL}/roles/lettore_foto", json={"mode": "fisso", "connection_id": local,
                                                      "model": "qwen3-vl:8b"}, headers=h)
    assert r.status_code == 200
    row = _row(db, "lettore_foto")
    assert row is not None and row.chosen_at is not None and row.fallback == "solo_locali"
    assert _choices(client, h)["lettore_foto"]["chosen"] is True
    assert first_choice.pending(db) == ["estrattore"]


def test_cloud_choice_keeps_normal_reserve(client: TestClient, db: Session,
                                           superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    cloud = _conn(client, h, "anthropic")
    client.put(f"{URL}/roles/estrattore", json={"mode": "fisso", "connection_id": cloud,
                                                "model": "claude-haiku-5-5"}, headers=h)
    row = _row(db, "estrattore")
    assert row is not None and row.chosen_at is not None and row.fallback == "consigliato"


def test_from_local_to_cloud_restores_normal_reserve(client: TestClient, db: Session,
                                                    superuser_token_headers: dict[str, str]) -> None:
    """Il «solo locali» messo dalla scelta sul PC non resta attaccato a una scelta cloud fatta dopo."""
    h = superuser_token_headers
    local = _conn(client, h, "ollama", "PC")
    cloud = _conn(client, h, "anthropic")
    client.put(f"{URL}/roles/lettore_foto", json={"mode": "fisso", "connection_id": local, "model": "qwen3-vl:8b"},
               headers=h)
    client.put(f"{URL}/roles/lettore_foto", json={"mode": "fisso", "connection_id": cloud,
                                                  "model": "claude-sonnet-5-5"}, headers=h)
    row = _row(db, "lettore_foto")
    assert row is not None and row.fallback == "consigliato" and row.chosen_at is not None


def test_cloud_to_cloud_keeps_chosen_reserve(client: TestClient, db: Session,
                                             superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    cloud = _conn(client, h, "anthropic")
    client.put(f"{URL}/roles/estrattore", json={"mode": "fisso", "connection_id": cloud, "model": "claude-haiku-5-5",
                                                "fallback": "fermati"}, headers=h)
    client.put(f"{URL}/roles/estrattore", json={"mode": "fisso", "connection_id": cloud,
                                                "model": "claude-sonnet-5-5"}, headers=h)
    row = _row(db, "estrattore")
    assert row is not None and row.fallback == "fermati"  # nessun passaggio dal PC al cloud: riserva invariata


def test_explicit_reserve_wins_over_local_default(client: TestClient, db: Session,
                                                  superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    local = _conn(client, h, "ollama", "PC")
    client.put(f"{URL}/roles/lettore_foto", json={"mode": "fisso", "connection_id": local, "model": "qwen3-vl:8b",
                                                  "fallback": "fermati"}, headers=h)
    row = _row(db, "lettore_foto")
    assert row is not None and row.fallback == "fermati"


def test_local_model_for_other_roles_keeps_reserve(client: TestClient, db: Session,
                                                   superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    local = _conn(client, h, "ollama", "PC")
    client.put(f"{URL}/roles/valutatore", json={"mode": "fisso", "connection_id": local, "model": "llama3.1:8b"},
               headers=h)
    row = _row(db, "valutatore")
    assert row is not None and row.fallback == "consigliato"


def test_local_choice_with_local_down_never_calls_cloud(client: TestClient, db: Session,
                                                        superuser_token_headers: dict[str, str],
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    """Scelta «sul PC» + modello locale fermo: nessuna chiamata al cloud (riserva «solo locali»)."""
    h = superuser_token_headers
    local = _conn(client, h, "ollama", "PC")
    _conn(client, h, "anthropic", "Personale")
    client.put(f"{URL}/roles/estrattore", json={"mode": "fisso", "connection_id": local, "model": "llama3.1:8b"},
               headers=h)
    fakes = {"PC": FakeProvider([ProviderError("unavailable", "Ollama spento")] * 5, is_local=True),
             "Personale": FakeProvider(['{"postings": []}'] * 5)}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fakes[conn.label])
    owner = db.exec(select(User).where(col(User.is_superuser).is_(True))).first()
    profile = Profile(owner_id=owner.id, name="Prova scelta")  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    try:
        with pytest.raises(runner.AllModelsFailed):
            runner.run_role("estrattore", {"testo": "pagina finta"}, profile_id=profile.id, session=db)
        assert fakes["Personale"].calls == []
    finally:
        db.delete(profile)
        db.commit()


# --- configurazioni con nome e «Tutti al consigliato» -----------------------------------------------------------

def _owner(db: Session) -> User:
    return db.exec(select(User).where(col(User.is_superuser).is_(True))).first()  # type: ignore[return-value]


def test_activate_clears_chosen_at_when_model_changes(db: Session) -> None:
    db.add(RoleSetting(role="lettore_foto", chosen_at=datetime.now(UTC)))
    db.add(RoleSetting(role="estrattore", chosen_at=datetime.now(UTC)))
    conn = ProviderConnection(kind="api", provider="anthropic", label="Personale")
    db.add(conn)
    db.commit()
    cfg = RoleConfig(owner_id=_owner(db).id, name="Prova", choices={
        "lettore_foto": {"mode": "fisso", "connection_id": str(conn.id), "model": "claude-sonnet-5-5"}})
    db.add(cfg)
    db.commit()
    configs.activate(db, cfg, {"lettore_foto": "Lettore di foto", "estrattore": "Lettore di pagine web"})
    assert _row(db, "lettore_foto").chosen_at is None  # type: ignore[union-attr]
    assert _row(db, "estrattore").chosen_at is not None  # type: ignore[union-attr]  # modello invariato


def test_activate_without_settings_leaves_roles_pending(db: Session) -> None:
    cfg = RoleConfig(owner_id=_owner(db).id, name="Vuota", choices={})
    db.add(cfg)
    db.commit()
    configs.activate(db, cfg, {"lettore_foto": "Lettore di foto"})
    assert first_choice.still_local(db, "lettore_foto")


def test_reset_clears_chosen_at_of_changed_freed_roles(client: TestClient, db: Session,
                                                       superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    local = _conn(client, h, "ollama", "PC")
    client.put(f"{URL}/roles/lettore_foto", json={"mode": "fisso", "connection_id": local, "model": "qwen3-vl:8b"},
               headers=h)
    client.put(f"{URL}/roles/estrattore", json={"mode": "auto"}, headers=h)
    assert client.post(f"{URL}/roles/reset", headers=h).status_code == 200
    assert _row(db, "lettore_foto").chosen_at is None  # type: ignore[union-attr]  # dal PC al consigliato
    assert _row(db, "estrattore").chosen_at is not None  # type: ignore[union-attr]  # era già «Automatico»


# --- notifica una volta sola, solo al superuser -----------------------------------------------------------------

def _notes(db: Session) -> list[Notification]:
    db.expire_all()
    return list(db.exec(select(Notification).where(col(Notification.kind) == first_choice_view.KIND)))


@pytest.fixture()
def profiles(db: Session):  # type: ignore[no-untyped-def]
    from tests.utils.user import create_random_user

    admin = Profile(owner_id=_owner(db).id, name="Admin scelta")
    plain = Profile(owner_id=create_random_user(db).id, name="Utente scelta")
    db.add(admin)
    db.add(plain)
    db.commit()
    yield admin, plain
    for p in (admin, plain):
        db.delete(p)
    db.commit()


def test_notification_once_and_only_to_superuser(db: Session, profiles) -> None:  # type: ignore[no-untyped-def]
    admin, plain = profiles
    db.add(ProviderConnection(kind="locale", provider="ollama", label="PC"))
    db.commit()
    assert first_choice_view.notify_once(db) is True
    assert first_choice_view.notify_once(db) is True  # già avvisato: nessuna seconda notifica
    notes = [n for n in _notes(db) if n.profile_id in (admin.id, plain.id)]
    assert [n.profile_id for n in notes] == [admin.id] and notes[0].link == "/settings/ai"
    assert notes[0].title and "Exception" not in (notes[0].body or "")


def test_notification_survives_read_and_old_date(db: Session, profiles) -> None:  # type: ignore[no-untyped-def]
    admin, _ = profiles
    db.add(ProviderConnection(kind="locale", provider="ollama", label="PC"))
    db.add(Notification(profile_id=admin.id, kind=first_choice_view.KIND, title="vecchia", link="/settings/ai",
                        read=True, created_at=datetime(2020, 1, 1, tzinfo=UTC)))
    db.commit()
    first_choice_view.notify_once(db)
    assert len([n for n in _notes(db) if n.profile_id == admin.id]) == 1  # una volta sola, anche dopo le 24 ore della deduplica normale


def test_no_notification_without_providers_or_when_chosen(db: Session, profiles) -> None:  # type: ignore[no-untyped-def]
    assert first_choice_view.notify_once(db) is False  # nessun provider: niente da chiedere
    db.add(ProviderConnection(kind="locale", provider="ollama", label="PC"))
    for role in first_choice.FREED_ROLES:
        db.add(RoleSetting(role=role, chosen_at=datetime.now(UTC)))
    db.commit()
    assert first_choice_view.notify_once(db) is False
    assert _notes(db) == []
