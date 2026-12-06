import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.ai.providers.base import ProviderError
from searchjob.core.config import settings
from searchjob.core.vault import vault
from tests.fakes.fake_provider import FakeProvider

URL = f"{settings.API_V1_STR}/ai"


@pytest.fixture(autouse=True)
def clean(db: Session) -> None:
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()
    vault.reset()
    vault.setup("password-test")


def test_api_key_not_returned_in_list(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    r = client.post(f"{URL}/connections", json={"kind": "api", "provider": "anthropic", "label": "Personale",
                                                 "api_key": "sk-segreta-123"}, headers=h)
    assert r.status_code == 200
    listing = client.get(f"{URL}/connections", headers=h).text
    assert "sk-segreta-123" not in listing and "Personale" in listing
    assert vault.get_secret(r.json()["secret_name"]) == "sk-segreta-123"


def test_api_key_saved_even_with_locked_vault(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    """R9, decisione D: le chiavi AI stanno nel livello a parte, il blocco della cassaforte non le chiude."""
    vault.lock()
    r = client.post(f"{URL}/connections", json={"kind": "api", "provider": "openai", "label": "x", "api_key": "k"},
                    headers=superuser_token_headers)
    assert r.status_code == 200 and "k" not in {v for v in r.json().values() if isinstance(v, str)}


def test_verify_reports_error_message(client: TestClient, superuser_token_headers: dict[str, str],
                                      monkeypatch: pytest.MonkeyPatch) -> None:
    h = superuser_token_headers
    cid = client.post(f"{URL}/connections", json={"kind": "locale", "provider": "ollama", "label": "PC"},
                      headers=h).json()["id"]

    class Down(FakeProvider):
        def list_models(self) -> list[str]:
            raise ProviderError("unavailable", "Ollama non risponde")

    monkeypatch.setattr(runner, "provider_factory", lambda conn: Down([]))
    body = client.post(f"{URL}/connections/{cid}/verify", headers=h).json()
    assert body == {"ok": False, "models": [], "error": "Ollama non risponde"}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: FakeProvider([], models=["qwen3:14b"]))
    assert client.post(f"{URL}/connections/{cid}/verify", headers=h).json()["ok"] is True


def test_roles_endpoint_with_no_connections_returns_reason(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    roles = client.get(f"{URL}/roles", headers=superuser_token_headers).json()
    assert isinstance(roles, list)
    for role in roles:
        assert role["recommendation"]["best"] is None and role["recommendation"]["reason"]


def test_level_and_role_setting(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    assert client.put(f"{URL}/level", json={"level": "qualita"}, headers=h).json()["level"] == "qualita"
    assert client.put(f"{URL}/level", json={"level": "altro"}, headers=h).status_code == 422
    cid = client.post(f"{URL}/connections", json={"kind": "locale", "provider": "ollama", "label": "PC"},
                      headers=h).json()["id"]
    r = client.put(f"{URL}/roles/valutatore", json={"mode": "fisso", "connection_id": cid, "model": "qwen3:14b"}, headers=h)
    assert r.status_code == 200 and r.json()["model"] == "qwen3:14b"


def test_verify_malformed_answer_is_not_500(client: TestClient, superuser_token_headers: dict[str, str],
                                           monkeypatch: pytest.MonkeyPatch) -> None:
    """B5: una risposta illeggibile del servizio dà «ok: false», mai un errore 500."""
    import httpx

    from searchjob.ai.providers.openai_compat import OpenAICompatProvider

    h = superuser_token_headers
    cid = client.post(f"{URL}/connections", json={"kind": "locale", "provider": "ollama", "label": "PC"},
                      headers=h).json()["id"]
    bad = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="<html>")))
    monkeypatch.setattr(runner, "provider_factory",
                        lambda conn: OpenAICompatProvider("http://x/v1", None, is_local=True, client=bad))
    r = client.post(f"{URL}/connections/{cid}/verify", headers=h)
    assert r.status_code == 200 and r.json()["ok"] is False


@pytest.mark.parametrize("body", [
    {"mode": "fisso", "connection_id": "00000000-0000-0000-0000-000000000001", "model": "m"},  # collegamento inesistente
    {"mode": "fisso", "model": None},  # «fisso» senza modello
    {"mode": "fisso", "model": "  "},
])
def test_set_role_validates(client: TestClient, superuser_token_headers: dict[str, str], body: dict) -> None:
    """B20: un ruolo fisso vuole un modello e un collegamento esistente."""
    r = client.put(f"{URL}/roles/valutatore", json=body, headers=superuser_token_headers)
    assert r.status_code == 422


def test_roles_recommendation_offers_a_specialised_model_only_to_its_roles(
        client: TestClient, superuser_token_headers: dict[str, str], db: Session,
        monkeypatch: pytest.MonkeyPatch) -> None:
    """NuExtract (`roles: [estrattore]`) non si raccomanda per scrivere un CV, anche se è l'unico modello."""
    from searchjob.ai.catalog import load_catalog
    from searchjob.ai.providers.nuextract import is_nuextract

    db.add(ProviderConnection(kind="locale", provider="ollama", label="pc"))
    db.commit()
    only = [m for m in load_catalog() if is_nuextract(m.id)]
    monkeypatch.setattr(runner, "catalog_for", lambda conn: only)
    roles = {r["role"]: r for r in client.get(f"{URL}/roles", headers=superuser_token_headers).json()}
    assert roles["estrattore"]["recommendation"]["best"]["id"] == only[0].id
    assert all(r["recommendation"]["best"] is None for name, r in roles.items() if name != "estrattore")
