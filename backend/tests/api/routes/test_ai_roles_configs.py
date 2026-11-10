"""Ruoli AI in ordine, modello per ruolo, configurazioni con nome e riserva (spec Selezione rapida §7)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.ai import configs, runner
from searchjob.ai.models import (
    AiCall,
    AiSettings,
    ProviderConnection,
    RoleConfig,
    RoleSetting,
)
from searchjob.core.config import settings
from searchjob.models import User
from tests.fakes.fake_provider import FakeProvider

URL = f"{settings.API_V1_STR}/ai"


def _wipe(db: Session) -> None:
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


def _roles(client: TestClient, h: dict[str, str]) -> dict[str, dict]:
    return {r["role"]: r for r in client.get(f"{URL}/roles", headers=h).json()}


def test_roles_listed_in_order_with_italian_names(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    roles = client.get(f"{URL}/roles", headers=superuser_token_headers).json()
    assert [r["role"] for r in roles][:3] == ["analista_documenti", "lettore_foto", "revisore"]
    first = roles[0]
    assert first["label"] == "Lettore di documenti" and first["group"] == "Profilo e CV"
    assert first["fallback"] == "consigliato" and first["warnings"] == [] and first["in_reserve"] is None
    assert first["requirements"]["category"] == "estrazione"
    assert all("_" not in r["label"] for r in roles)


def test_choice_different_from_recommended_warns_about_cost(client: TestClient,
                                                            superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    cid = _conn(client, h)
    body = {"mode": "fisso", "connection_id": cid, "model": "claude-opus-5-5", "fallback": "fermati"}
    assert client.put(f"{URL}/roles/valutatore_lotto", json=body, headers=h).status_code == 200
    row = _roles(client, h)["valutatore_lotto"]
    assert row["fallback"] == "fermati" and row["model"] == "claude-opus-5-5"
    assert row["recommendation"]["best"]["id"] != "claude-opus-5-5"
    assert any("volte il consigliato" in w for w in row["warnings"])
    client.put(f"{URL}/roles/valutatore_lotto", json={"mode": "fisso", "connection_id": cid, "model": "mio-modello"},
               headers=h)
    row = _roles(client, h)["valutatore_lotto"]
    assert row["warnings"] == ["Caratteristiche non note: non posso controllare se va bene"]
    assert row["fallback"] == "fermati"  # senza `fallback` nel corpo resta quella scelta prima


def test_back_to_recommended_resets_fallback(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    """«Torna al consigliato» non lascia «fermati»: il ruolo automatico non perde la riserva senza dirlo."""
    h = superuser_token_headers
    cid = _conn(client, h)
    client.put(f"{URL}/roles/valutatore", json={"mode": "fisso", "connection_id": cid, "model": "claude-opus-5-5",
                                                "fallback": "fermati"}, headers=h)
    client.post(f"{URL}/configs", json={"name": "Prova"}, headers=h)
    assert client.put(f"{URL}/roles/valutatore", json={"mode": "auto"}, headers=h).status_code == 200
    assert _roles(client, h)["valutatore"]["fallback"] == "consigliato"
    builtin = next(c for c in client.get(f"{URL}/configs", headers=h).json() if c["builtin"])
    client.post(f"{URL}/configs/{builtin['id']}/activate", headers=h)
    assert not next(c for c in client.get(f"{URL}/configs", headers=h).json() if c["builtin"])["modified"]


def test_unknown_role_is_404(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    r = client.put(f"{URL}/roles/inesistente", json={"mode": "auto"}, headers=superuser_token_headers)
    assert r.status_code == 404


def test_reset_all_to_recommended(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    cid = _conn(client, h)
    for role in ("valutatore", "copywriter"):
        client.put(f"{URL}/roles/{role}", json={"mode": "fisso", "connection_id": cid, "model": "claude-opus-5-5",
                                                "fallback": "solo_locali"}, headers=h)
    assert client.post(f"{URL}/roles/reset", headers=h).status_code == 200
    for row in _roles(client, h).values():
        assert row["mode"] == "auto" and row["model"] is None and row["fallback"] == "consigliato"


def test_reserve_shown_and_cleared_by_successful_verify(client: TestClient, superuser_token_headers: dict[str, str],
                                                        db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    h = superuser_token_headers
    cid = _conn(client, h)
    client.put(f"{URL}/roles/valutatore", json={"mode": "fisso", "connection_id": cid, "model": "claude-opus-5-5"},
               headers=h)
    row = db.get(RoleSetting, "valutatore")
    db.refresh(row)
    row.reserve_model, row.reserve_reason = "claude-haiku-5-5", "Personale/claude-opus-5-5: credito finito"  # type: ignore[union-attr]
    row.reserve_since = datetime(2026, 11, 9, 9, 0, tzinfo=UTC)  # type: ignore[union-attr]
    db.add(row)
    db.commit()
    reserve = _roles(client, h)["valutatore"]["in_reserve"]
    assert reserve["model"] == "claude-haiku-5-5" and "credito finito" in reserve["reason"] and reserve["since"]
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([], models=["claude-opus-5-5"]))
    assert client.post(f"{URL}/connections/{cid}/verify", headers=h).json()["ok"] is True
    assert _roles(client, h)["valutatore"]["in_reserve"] is None


def test_configs_save_activate_rename_delete(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    configs = client.get(f"{URL}/configs", headers=h).json()
    assert [c["name"] for c in configs] == ["Consigliata"] and configs[0]["builtin"]
    cid = _conn(client, h)
    client.put(f"{URL}/level", json={"level": "economico"}, headers=h)
    client.put(f"{URL}/roles/copywriter", json={"mode": "fisso", "connection_id": cid, "model": "claude-haiku-5-5"},
               headers=h)
    eco = client.post(f"{URL}/configs", json={"name": "Economica"}, headers=h).json()
    assert eco["active"] and not eco["modified"] and eco["level"] == "economico"
    assert eco["choices"]["copywriter"]["model"] == "claude-haiku-5-5"

    builtin = next(c for c in client.get(f"{URL}/configs", headers=h).json() if c["builtin"])
    out = client.post(f"{URL}/configs/{builtin['id']}/activate", headers=h).json()
    assert out["config"]["active"] and out["warnings"] == []
    assert client.get(f"{URL}/level", headers=h).json()["level"] == "bilanciato"
    assert _roles(client, h)["copywriter"]["mode"] == "auto"

    client.post(f"{URL}/configs/{eco['id']}/activate", headers=h)
    assert _roles(client, h)["copywriter"]["model"] == "claude-haiku-5-5"
    client.put(f"{URL}/roles/valutatore", json={"mode": "auto", "fallback": "fermati"}, headers=h)
    eco = next(c for c in client.get(f"{URL}/configs", headers=h).json() if c["id"] == eco["id"])
    assert eco["active"] and eco["modified"]
    eco = client.patch(f"{URL}/configs/{eco['id']}", json={"update_from_current": True}, headers=h).json()
    assert not eco["modified"] and eco["choices"]["valutatore"]["fallback"] == "fermati"
    eco = client.patch(f"{URL}/configs/{eco['id']}", json={"name": "Risparmio"}, headers=h).json()
    assert eco["name"] == "Risparmio"

    assert client.delete(f"{URL}/configs/{builtin['id']}", headers=h).status_code == 409
    assert client.patch(f"{URL}/configs/{builtin['id']}", json={"name": "X"}, headers=h).status_code == 409
    assert client.delete(f"{URL}/configs/{eco['id']}", headers=h).status_code == 200
    assert [c["name"] for c in client.get(f"{URL}/configs", headers=h).json()] == ["Consigliata"]


def test_config_names_never_required_and_unique(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    first = client.post(f"{URL}/configs", json={"name": "  "}, headers=h).json()
    assert first["name"] == "Configurazione 1"
    assert client.post(f"{URL}/configs", json={}, headers=h).json()["name"] == "Configurazione 2"
    assert client.post(f"{URL}/configs", json={"name": "Consigliata"}, headers=h).json()["name"] == "Consigliata 2"
    renamed = client.patch(f"{URL}/configs/{first['id']}", json={"name": ""}, headers=h).json()
    assert renamed["name"] == "Configurazione 1"


def test_deleted_key_puts_roles_back_to_automatic(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    cid = _conn(client, h)
    client.put(f"{URL}/roles/copywriter", json={"mode": "fisso", "connection_id": cid, "model": "claude-haiku-5-5"},
               headers=h)
    cfg = client.post(f"{URL}/configs", json={"name": "Qualità"}, headers=h).json()
    client.delete(f"{URL}/connections/{cid}", headers=h)
    out = client.post(f"{URL}/configs/{cfg['id']}/activate", headers=h).json()
    assert out["warnings"] and "Autore delle lettere" in out["warnings"][0]
    assert _roles(client, h)["copywriter"]["mode"] == "auto"


def test_configs_only_for_admin_and_no_writes_otherwise(client: TestClient, normal_user_token_headers: dict[str, str],
                                                        db: Session) -> None:
    h = normal_user_token_headers
    assert client.get(f"{URL}/roles", headers=h).status_code == 200
    assert client.get(f"{URL}/configs", headers=h).status_code == 403  # spec §7.3: solo amministratore
    assert client.post(f"{URL}/configs", json={"name": "Mia"}, headers=h).status_code == 403
    assert client.post(f"{URL}/roles/reset", headers=h).status_code == 403
    assert db.exec(select(RoleConfig)).all() == []  # una GET rifiutata non crea «Consigliata»


def test_activating_does_not_touch_other_users_configs(db: Session, normal_user_token_headers: dict[str, str]) -> None:
    owners = db.exec(select(User)).all()[:2]  # la fixture garantisce il secondo utente
    assert len(owners) == 2
    mine, theirs = (RoleConfig(owner_id=o.id, name="Economica", active=True) for o in owners)
    db.add_all([mine, theirs])
    db.commit()
    configs.activate(db, mine, {})
    db.refresh(theirs)
    assert theirs.active and mine.active
    ids = {c.id for c in configs.list_configs(db, owners[0].id)}
    assert mine.id in ids and theirs.id not in ids
