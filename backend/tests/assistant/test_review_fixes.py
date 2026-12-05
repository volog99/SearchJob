"""Correzioni della revisione finale della Fase 4 (I4, I5, I6, M1, M2, M3, M4, M7)."""

import io
import json
import sys
import uuid
import zipfile
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.assistant import chat as chat_mod
from searchjob.assistant.devmode import run as dev_run
from searchjob.assistant.devmode.models import DevChange
from searchjob.connectors.models import Connector
from searchjob.core.config import settings
from searchjob.core.tasks import Task
from searchjob.core.vault import vault
from searchjob.models import User
from searchjob.plugins import install as plugin_install
from searchjob.plugins.models import Plugin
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
    db.exec(delete(Plugin))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    monkeypatch.setattr(plugin_install, "PLUGINS_DIR", tmp_path / "plugins")
    h, log = superuser_token_headers, tmp_path / "inviati.txt"
    conn = client.post(f"{API}/connectors", json={"name": "Posta", "transport": "stdio",
                                                  "command": [sys.executable, SERVER, str(log)]}, headers=h).json()
    client.post(f"{API}/connectors/{conn['id']}/verify", headers=h)
    pid = client.post(f"{API}/profiles/", json={"name": f"Rev {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    cid = client.post(f"{API}/profiles/{pid}/conversations", json={}, headers=h).json()["id"]

    def say(*answers: Any) -> tuple[list[dict], FakeProvider]:
        fake = FakeProvider([a if isinstance(a, str) else json.dumps(a, ensure_ascii=False) for a in answers])
        monkeypatch.setattr(runner, "provider_factory", lambda c: fake)
        r = client.post(f"{API}/conversations/{cid}/messages", json={"text": "Aiutami"}, headers=h)
        return _events(r.text), fake
    return {"client": client, "h": h, "say": say, "log": log, "conn": conn, "db": db, "pid": pid}


def test_read_only_tool_needs_user_trust(env: dict[str, Any]) -> None:
    client, h, conn = env["client"], env["h"], env["conn"]
    _, fake = env["say"]({"strumento": "connettore.posta.cerca", "argomenti": {"testo": "x"}},
                         {"risposta": "Ok.", "proposta": None})
    assert "Trovate 2 email" not in json.dumps(fake.calls[1], ensure_ascii=False)  # non autorizzato: non eseguito
    r = client.put(f"{API}/connectors/{conn['id']}/tools/cerca/trust", json={"trusted": True}, headers=h)
    assert r.status_code == 200 and r.json()["trusted_tools"] == ["cerca"]
    _, fake = env["say"]({"strumento": "connettore.posta.cerca", "argomenti": {"testo": "x"}},
                         {"risposta": "Ok.", "proposta": None})
    assert "Trovate 2 email" in json.dumps(fake.calls[1], ensure_ascii=False)
    assert client.put(f"{API}/connectors/{conn['id']}/tools/invia/trust", json={"trusted": True},
                      headers=h).status_code == 409  # uno strumento con effetti non diventa mai «senza conferma»


def test_connector_proposal_described_by_server_and_validated(env: dict[str, Any]) -> None:
    conn = env["conn"]
    good = {"tipo": "azione_connettore", "etichetta": "Salva l'annuncio", "connector_id": conn["id"],
            "tool": "invia", "args": {"testo": "ciao"}}
    events, _ = env["say"]({"risposta": "Procedo?", "proposta": good})
    proposal = events[-1]["message"]["data"]["proposta"]
    assert "Posta" in proposal["dettaglio"] and "invia" in proposal["dettaglio"] and "ciao" in proposal["dettaglio"]
    unknown = {**good, "tool": "cancella_tutto"}
    events, _ = env["say"]({"risposta": "Procedo?", "proposta": unknown})
    assert events[-1]["message"]["data"]["proposta"] is None  # strumento inesistente: nessuna proposta


def test_failed_action_can_be_retried(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    client, h, conn = env["client"], env["h"], env["conn"]
    proposal = {"tipo": "azione_connettore", "etichetta": "Invia", "connector_id": conn["id"], "tool": "invia",
                "args": {"testo": "ciao"}}
    mid = env["say"]({"risposta": "Invio?", "proposta": proposal})[0][-1]["message"]["id"]
    vault.lock()
    assert client.post(f"{API}/chat-messages/{mid}/confirm", headers=h).status_code == 423
    vault.unlock("password-test")
    assert client.post(f"{API}/chat-messages/{mid}/confirm", headers=h).status_code == 200


def test_unexpected_error_becomes_error_event(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*a: Any, **k: Any) -> Any:
        raise RuntimeError("guasto imprevisto")
    monkeypatch.setattr(chat_mod, "run_role", boom)
    events, _ = env["say"]({"risposta": "x", "proposta": None})
    assert events[-1]["type"] == "error" and "imprevisto" in events[-1]["label"]


def test_malformed_plugin_commands_rejected_and_isolated(env: dict[str, Any]) -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("plugin.yaml", yaml.safe_dump({"nome": "rotto", "versione": "1"}))
        z.writestr("roles/r/role.yaml", yaml.safe_dump({"name": "r", "requirements": {"category": "scrittura"},
                                                        "output_schema": {"type": "object"}}))
        z.writestr("roles/r/system.md", "x")
        z.writestr("comandi.yaml", yaml.safe_dump([{"id": "c", "ruolo": "r", "campi": "abc"}]))
    r = env["client"].post(f"{API}/plugins", headers=env["h"], files={"file": ("p.zip", buf.getvalue())})
    assert r.status_code == 422 and "campi" in r.json()["detail"]
    env["db"].add(Plugin(name="vecchio", version="1", installed_by=env["db"].exec(select(User)).first().id,  # type: ignore[union-attr]
                         commands=[{"id": "c", "ruolo": "r", "campi": "abc"}]))
    env["db"].commit()
    events, _ = env["say"]({"risposta": "Ciao.", "proposta": None})  # un plugin già rotto non blocca la chat
    assert events[-1]["type"] == "message"


def test_localhost_connector_admin_only(env: dict[str, Any], normal_user_token_headers: dict[str, str]) -> None:
    body = {"name": "Locale", "transport": "http", "url": "http://localhost:9000/mcp"}
    assert env["client"].post(f"{API}/connectors", json=body, headers=normal_user_token_headers).status_code == 403
    assert env["client"].post(f"{API}/connectors", json=body, headers=env["h"]).status_code == 200


def test_dev_change_off_shared_queue_and_recovered(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db = env["db"]
    started: list[dict] = []
    monkeypatch.setattr(dev_run, "threading", SimpleNamespace(Thread=lambda target, args, daemon: type(
        "T", (), {"start": lambda self: started.append(args[0]), "is_alive": lambda self: False})()))
    owner = db.exec(select(User).where(User.is_superuser == True)).first()  # noqa: E712
    change = dev_run.start_change(db, owner, "una modifica qualsiasi")
    assert started and db.exec(select(Task).where(Task.kind == "devmode.run")).first() is None
    assert dev_run.recover(db) >= 1
    db.refresh(change)
    assert change.status == "errore"


def test_dev_task_pseudonymized_before_agent(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db = env["db"]
    owner = db.exec(select(User).where(User.is_superuser == True)).first()  # noqa: E712
    from searchjob.profiles.models import Profile
    db.add(Profile(owner_id=owner.id, name="Lucia Verdi", sheet={"basics": {"name": "Lucia Verdi"}}))  # type: ignore[union-attr]
    db.commit()
    seen: list[str] = []
    assert dev_run.agent_text(db, owner, "Correggi il CV di Lucia Verdi") != "Correggi il CV di Lucia Verdi"
    seen.append(dev_run.agent_text(db, owner, "Correggi il CV di Lucia Verdi"))
    assert "Lucia Verdi" not in seen[0] and isinstance(DevChange, type)


def test_same_name_connectors_both_offered(env: dict[str, Any]) -> None:
    client, h = env["client"], env["h"]
    other = client.post(f"{API}/connectors", json={"name": "posta!", "transport": "stdio",
                                                   "command": [sys.executable, SERVER]}, headers=h).json()
    client.post(f"{API}/connectors/{other['id']}/verify", headers=h)
    _, fake = env["say"]({"risposta": "Ok.", "proposta": None})
    catalog = json.dumps(fake.calls[0], ensure_ascii=False)
    assert "connettore.posta.invia" in catalog and f"connettore.posta-{other['id'][:4]}.invia" in catalog
