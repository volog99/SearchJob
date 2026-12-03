import sys
import uuid
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.connectors import mcp_client
from searchjob.connectors.models import Connector
from searchjob.core.config import settings
from searchjob.core.vault import vault

API = settings.API_V1_STR
SERVER = str(Path(__file__).parents[1] / "fakes" / "fake_mcp_server.py")


@pytest.fixture()
def env(client: Any, superuser_token_headers: dict[str, str], tmp_path: Path) -> dict[str, Any]:
    vault.reset()
    vault.setup("password-test")
    log = tmp_path / "inviati.txt"
    body = {"name": f"Posta finta {uuid.uuid4().hex[:12]}", "transport": "stdio",
            "command": [sys.executable, SERVER, str(log)], "token": "segreto-finto-123"}
    created = client.post(f"{API}/connectors", json=body, headers=superuser_token_headers)
    assert created.status_code == 200, created.text
    return {"client": client, "h": superuser_token_headers, "id": created.json()["id"], "log": log}


def test_stdio_connector_verify_and_call(env: dict[str, Any]) -> None:
    client, h, cid = env["client"], env["h"], env["id"]
    verified = client.post(f"{API}/connectors/{cid}/verify", headers=h).json()
    assert verified["status"] == "ok"
    tools = {t["name"]: t for t in verified["tools"]}
    assert tools["cerca"]["read_only"] is True and tools["invia"]["read_only"] is False
    r = client.post(f"{API}/connectors/{cid}/tools/cerca/call", json={"args": {"testo": "Acme"}}, headers=h)
    assert r.status_code == 200 and "Acme Finta" in r.json()["text"] and r.json()["is_error"] is False


def test_connector_ownership_and_admin_only_stdio(env: dict[str, Any], normal_user_token_headers: dict[str, str]) -> None:
    client, other, cid = env["client"], normal_user_token_headers, env["id"]
    assert client.post(f"{API}/connectors/{cid}/verify", headers=other).status_code == 404
    assert client.post(f"{API}/connectors/{cid}/tools/cerca/call", json={"args": {}}, headers=other).status_code == 404
    assert client.delete(f"{API}/connectors/{cid}", headers=other).status_code == 404
    assert all(c["id"] != cid for c in client.get(f"{API}/connectors", headers=other).json())
    stdio = {"name": "Locale", "transport": "stdio", "command": [sys.executable, SERVER]}
    assert client.post(f"{API}/connectors", json=stdio, headers=other).status_code == 403
    bad = {"name": "Rete di casa", "transport": "http", "url": "http://192.168.1.10/mcp"}
    assert client.post(f"{API}/connectors", json=bad, headers=other).status_code == 422
    ok = {"name": "Remoto", "transport": "http", "url": "https://mcp.example.com/mcp"}
    created = client.post(f"{API}/connectors", json=ok, headers=other)
    assert created.status_code == 200 and created.json()["enabled"] is True
    proposal = {**ok, "name": "Da proposta", "enabled": False}  # «Aggiungi alla mia libreria»: nasce spento
    assert client.post(f"{API}/connectors", json=proposal, headers=other).json()["enabled"] is False


def test_hostile_and_huge_results(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    client, h, cid = env["client"], env["h"], env["id"]
    big = client.post(f"{API}/connectors/{cid}/tools/enorme/call", json={"args": {}}, headers=h).json()
    assert len(big["text"]) <= mcp_client.MAX_RESULT + 50
    monkeypatch.setattr(mcp_client, "TIMEOUT", 3)
    slow = client.post(f"{API}/connectors/{cid}/tools/lento/call", json={"args": {}}, headers=h)
    assert slow.status_code == 502 and "tempo" in slow.json()["detail"].lower()
    broken = {"name": "Spento", "transport": "stdio", "command": [sys.executable, "-c", "import sys; sys.exit(1)"]}
    bid = client.post(f"{API}/connectors", json=broken, headers=h).json()["id"]
    state = client.post(f"{API}/connectors/{bid}/verify", headers=h).json()
    assert state["status"] == "errore" and state["last_error"]


def test_token_in_vault_not_in_db(env: dict[str, Any], db: Session) -> None:
    row = db.get(Connector, uuid.UUID(env["id"]))
    assert row is not None and "segreto-finto-123" not in str(row.model_dump())
    assert vault.get_secret(f"connector:{env['id']}") == "segreto-finto-123"
    vault.lock()
    assert env["client"].post(f"{API}/connectors/{env['id']}/verify", headers=env["h"]).status_code == 423
    vault.unlock("password-test")
    assert env["client"].delete(f"{API}/connectors/{env['id']}", headers=env["h"]).status_code == 204
    assert vault.get_secret(f"connector:{env['id']}") is None
    assert db.exec(select(Connector).where(Connector.id == uuid.UUID(env["id"]))).first() is None


def test_result_cut_while_reading(monkeypatch: pytest.MonkeyPatch) -> None:
    read: list[int] = []

    def parts() -> Any:
        for i in range(1000):
            read.append(i)
            yield "y" * 3000
    text = mcp_client._collect(parts())
    assert len(text) <= mcp_client.MAX_RESULT + 50 and "tagliato" in text
    assert len(read) <= mcp_client.MAX_RESULT // 3000 + 2  # smette di leggere appena supera il limite
    seen: dict[str, Any] = {}
    monkeypatch.setattr(mcp_client, "streamable_http_client", lambda url, **kw: seen.update(kw) or object())
    mcp_client._server(Connector(owner_id=uuid.uuid4(), name="x", transport="http", url="https://x/mcp"), None)
    assert seen["max_sse_event_size"] == mcp_client.MAX_EVENT


def test_url_checked_again_at_every_call() -> None:
    """Un indirizzo che ora punta alla rete di casa viene rifiutato anche se era valido alla creazione (analisi S14)."""
    from searchjob.connectors import mcp_client
    from searchjob.connectors.models import Connector

    conn = Connector(owner_id=uuid.uuid4(), name="finto", transport="http", url="https://192.168.1.10/mcp")
    with pytest.raises(mcp_client.ConnectorError, match="https pubblico"):
        mcp_client._server(conn, None)
