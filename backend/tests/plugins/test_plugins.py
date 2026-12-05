import io
import json
import stat
import uuid
import zipfile
from pathlib import Path
from typing import Any

import pytest
from sqlmodel import Session, delete

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.core.config import settings
from searchjob.plugins import install as plugin_install
from searchjob.plugins.models import Plugin
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

API = settings.API_V1_STR
ROLE = {"name": "riassunto", "description": "Riassume un testo", "requirements": {"category": "scrittura"},
        "output_schema": {"type": "object", "required": ["testo"], "properties": {"testo": {"type": "string"}}}}


def _zip(files: dict[str, str | bytes], symlink: str | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, content in files.items():
            z.writestr(name, content)
        if symlink:
            info = zipfile.ZipInfo(symlink)
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, "/etc/passwd")
    return buf.getvalue()


def _valid(version: str = "1.0", **extra: str | bytes) -> dict[str, str | bytes]:
    import yaml
    return {"plugin.yaml": yaml.safe_dump({"nome": "testi", "versione": version, "descrizione": "Comandi di testo"}),
            "roles/riassunto/role.yaml": yaml.safe_dump(ROLE),
            "roles/riassunto/system.md": "Riassumi il testo ricevuto in tre righe.",
            "comandi.yaml": yaml.safe_dump([{"id": "riassumi", "titolo": "Riassumi un testo", "ruolo": "riassunto",
                                             "campi": [{"nome": "testo", "etichetta": "Testo", "tipo": "testo_lungo"}]}]),
            "connettori.yaml": yaml.safe_dump([{"nome": "Calendario", "transport": "http",
                                                "url": "https://mcp.example.com/calendario"}]),
            **extra}


@pytest.fixture()
def env(client: Any, superuser_token_headers: dict[str, str], db: Session, tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    monkeypatch.setattr(plugin_install, "PLUGINS_DIR", tmp_path / "plugins")
    db.exec(delete(Plugin))  # type: ignore[call-overload]  # DB dei test condiviso (errore n. 28)
    db.commit()
    h = superuser_token_headers

    def upload(data: bytes, headers: dict[str, str] | None = None, replace: bool = False) -> Any:
        return client.post(f"{API}/plugins?replace={str(replace).lower()}", headers=headers or h,
                           files={"file": ("plugin.zip", data, "application/zip")})
    return {"client": client, "h": h, "db": db, "upload": upload, "dir": tmp_path / "plugins"}


def test_install_valid_plugin_and_run_command(env: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    client, h, db = env["client"], env["h"], env["db"]
    r = env["upload"](_zip(_valid()))
    assert r.status_code == 200, r.text
    plugin = r.json()
    assert plugin["commands"][0]["id"] == "riassumi" and plugin["connectors"][0]["nome"] == "Calendario"
    # nel DB condiviso altri test hanno già un «Lucia Verdi» (nome doppio → 409 dall'API): si crea a mano
    me = uuid.UUID(client.get(f"{API}/users/me", headers=h).json()["id"])
    profile = Profile(owner_id=me, name="Lucia Verdi")
    db.add(profile)
    db.commit()
    pid = str(profile.id)
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    fake = FakeProvider([json.dumps({"testo": "Riassunto pronto."})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    out = client.post(f"{API}/profiles/{pid}/plugins/{plugin['id']}/commands/riassumi",
                      json={"inputs": {"testo": "Sono Lucia Verdi e cerco lavoro."}}, headers=h)
    assert out.status_code == 200 and out.json() == {"testo": "Riassunto pronto."}
    assert "Lucia Verdi" not in json.dumps(fake.calls, ensure_ascii=False)
    assert db.get(Profile, uuid.UUID(pid)) is not None


@pytest.mark.parametrize(("files", "symlink", "reason"), [
    (_valid(**{"script.py": "import os"}), None, "eseguibil"),
    (_valid(**{"../fuori.yaml": "x: 1"}), None, "percors"),
    (_valid(), "roles/link.md", "collegament"),
    (_valid(**{"grande.md": "x" * 6_000_000}), None, "grande"),
    ({k: v for k, v in _valid().items() if k != "plugin.yaml"}, None, "plugin.yaml"),
    (_valid(**{"comandi.yaml": "- {id: x, titolo: X, ruolo: inesistente, campi: []}"}), None, "ruolo"),
])
def test_rejects_code_traversal_and_bombs(env: dict[str, Any], files: dict, symlink: str | None, reason: str) -> None:
    r = env["upload"](_zip(files, symlink))
    assert r.status_code == 422 and reason in r.json()["detail"].lower(), r.text
    assert not any(env["dir"].glob("*/script.py")) and not (env["dir"].parent / "fuori.yaml").exists()


def test_disabled_plugin_command_refused(env: dict[str, Any]) -> None:
    client, h = env["client"], env["h"]
    plugin = env["upload"](_zip(_valid())).json()
    assert client.put(f"{API}/plugins/{plugin['id']}", json={"enabled": False}, headers=h).json()["enabled"] is False
    pid = client.post(f"{API}/profiles/", json={"name": f"Spento {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    r = client.post(f"{API}/profiles/{pid}/plugins/{plugin['id']}/commands/riassumi", json={"inputs": {}}, headers=h)
    assert r.status_code == 409


def test_only_admin_installs_and_replace(env: dict[str, Any], normal_user_token_headers: dict[str, str]) -> None:
    client, h = env["client"], env["h"]
    assert env["upload"](_zip(_valid()), normal_user_token_headers).status_code == 403
    first = env["upload"](_zip(_valid()))
    assert env["upload"](_zip(_valid("1.1"))).status_code == 409
    second = env["upload"](_zip(_valid("1.1")), replace=True)
    assert second.status_code == 200 and second.json()["version"] == "1.1" and second.json()["id"] == first.json()["id"]
    assert any(p["name"] == "testi" for p in client.get(f"{API}/plugins", headers=normal_user_token_headers).json())
    assert client.delete(f"{API}/plugins/{first.json()['id']}", headers=normal_user_token_headers).status_code == 403
    assert client.delete(f"{API}/plugins/{first.json()['id']}", headers=h).status_code == 204
    assert not (env["dir"] / "testi").exists()


def test_a_broken_role_yaml_says_where_without_the_raw_text(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(plugin_install, "PLUGINS_DIR", tmp_path)
    broken = {"roles/riassunto/role.yaml": b"name: riassunto\nlabel: a: b\n"}
    with pytest.raises(plugin_install.PluginError) as error:
        plugin_install.write_plugin("finto", broken)
    assert str(error.value) == "Ruolo «riassunto» non valido: role.yaml scritto male (riga 2, colonna 9)"
