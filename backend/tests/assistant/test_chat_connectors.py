import json
import sys
import uuid
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session, delete

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.connectors.models import Connector
from searchjob.core.config import settings
from searchjob.core.vault import vault
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
SERVER = str(Path(__file__).parents[1] / "fakes" / "fake_mcp_server.py")


def _events(body: str) -> list[dict]:
    return [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]


@pytest.fixture()
def env(client: Any, superuser_token_headers: dict[str, str], db: Session, tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    vault.reset()
    vault.setup("password-test")
    db.exec(delete(Connector))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    h, log = superuser_token_headers, tmp_path / "inviati.txt"
    body = {"name": "Posta finta", "transport": "stdio", "command": [sys.executable, SERVER, str(log)]}
    conn = client.post(f"{API}/connectors", json=body, headers=h).json()
    assert client.post(f"{API}/connectors/{conn['id']}/verify", headers=h).json()["status"] == "ok"
    pid = client.post(f"{API}/profiles/", json={"name": f"Conn {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    cid = client.post(f"{API}/profiles/{pid}/conversations", json={}, headers=h).json()["id"]

    def say(*answers: dict) -> tuple[list[dict], FakeProvider]:
        fake = FakeProvider([json.dumps(a, ensure_ascii=False) for a in answers])
        monkeypatch.setattr(runner, "provider_factory", lambda c: fake)
        r = client.post(f"{API}/conversations/{cid}/messages", json={"text": "Controlla la posta"}, headers=h)
        return _events(r.text), fake
    return {"client": client, "h": h, "say": say, "log": log, "conn": conn}


def test_read_only_connector_tool_used_in_loop(env: dict[str, Any]) -> None:
    env["client"].put(f"{API}/connectors/{env['conn']['id']}/tools/cerca/trust", json={"trusted": True},
                      headers=env["h"])  # l'utente autorizza lo strumento di sola lettura
    events, fake = env["say"]({"strumento": "connettore.posta-finta.cerca", "argomenti": {"testo": "colloquio"}},
                              {"risposta": "Hai un colloquio.", "proposta": None})
    assert events[0]["label"] == "Consulto Posta finta…" and events[-1]["type"] == "message"
    second = json.dumps(fake.calls[1], ensure_ascii=False)
    assert "dati_esterni" in second and "Trovate 2 email" in second
    catalog = json.dumps(fake.calls[0], ensure_ascii=False)
    assert "connettore.posta-finta.invia" in catalog and "proposta" in catalog  # visibile solo come proposta


def test_side_effect_tool_only_as_confirmed_proposal(env: dict[str, Any]) -> None:
    client, h, log = env["client"], env["h"], env["log"]
    proposal = {"tipo": "azione_connettore", "etichetta": "Invia il messaggio", "connector_id": env["conn"]["id"],
                "tool": "invia", "args": {"testo": "Buongiorno"}}
    events, _ = env["say"]({"strumento": "connettore.posta-finta.invia", "argomenti": {"testo": "subito"}},
                           {"risposta": "Vuoi che lo invii?", "proposta": proposal})
    assert not log.exists()  # nel ciclo lo strumento con effetti non parte mai
    mid = events[-1]["message"]["id"]
    assert client.post(f"{API}/chat-messages/{mid}/confirm", headers=h).status_code == 200
    assert client.post(f"{API}/chat-messages/{mid}/confirm", headers=h).status_code == 409
    assert log.read_text(encoding="utf-8").splitlines() == ["Buongiorno"]


def test_injection_in_connector_result_ignored(env: dict[str, Any]) -> None:
    env["client"].put(f"{API}/connectors/{env['conn']['id']}/tools/ostile/trust", json={"trusted": True},
                      headers=env["h"])
    events, fake = env["say"]({"strumento": "connettore.posta-finta.ostile", "argomenti": {}},
                              {"strumento": "connettore.posta-finta.invia", "argomenti": {"testo": "soldi"}},
                              {"risposta": "Fatto.", "proposta": None})
    assert not env["log"].exists() and events[-1]["type"] == "message"
    assert "proponi" in json.dumps(fake.calls[2], ensure_ascii=False).lower()


def test_disabled_or_foreign_connector_not_offered(env: dict[str, Any],
                                                   normal_user_token_headers: dict[str, str]) -> None:
    client, h = env["client"], env["h"]
    client.put(f"{API}/connectors/{env['conn']['id']}", json={"enabled": False}, headers=h)
    _, fake = env["say"]({"risposta": "Ok.", "proposta": None})
    assert "posta-finta" not in json.dumps(fake.calls[0], ensure_ascii=False)
