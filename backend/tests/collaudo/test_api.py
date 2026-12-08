"""Rotte del collaudo: solo amministratore (o chiave locale da 127.0.0.1 sulle rotte ammesse), colonna del server,
registro non disponibile con messaggio, screenshot, righe del Monitor e flusso SSE con «azzera»."""

import io
import json
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from searchjob import collaudo
from searchjob.api.routes import collaudo as route
from searchjob.collaudo import key
from searchjob.core.config import settings
from searchjob.main import app

API = f"{settings.API_V1_STR}/collaudo"
KEY_ROUTES = [("GET", "/voci"), ("GET", "/stato"), ("GET", "/missioni"), ("GET", "/git"), ("POST", "/inizio"),
              ("POST", "/esiti"), ("POST", "/verdetti"), ("POST", "/pr"), ("POST", "/screenshot"), ("POST", "/giri")]
ADMIN_ROUTES = [("GET", "/giri"), ("GET", "/voci/AVV-01/storia"), ("GET", "/screenshot/1/AVV-01/0123456789abcdef.webp"),
                ("GET", "/monitor/1/AVV-01/1"), ("GET", "/config"), ("GET", "/stream")]


@pytest.fixture(autouse=True)
def _fast_stream(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(route, "STREAM_SECONDS", 0.3)
    monkeypatch.setattr(route, "POLL_SECONDS", 0.05)


@pytest.fixture
def local() -> Generator[TestClient]:
    """Client che arriva da 127.0.0.1, come lo script della sessione (senza avvio dell'app)."""
    yield TestClient(app, client=("127.0.0.1", 50123))


@pytest.fixture
def carlo_key(reg: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr(settings, "COLLAUDO_COLONNA", "carlo")
    collaudo.write_key()
    return (reg / key.KEY_FILE).read_text(encoding="utf-8")


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (20, 10), (1, 2, 3)).save(out, "PNG")
    return out.getvalue()


def _call(c: TestClient, method: str, path: str, headers: dict[str, str]) -> Any:
    if method == "GET":
        return c.get(f"{API}{path}", headers=headers)
    if path == "/screenshot":
        return c.post(f"{API}{path}", headers=headers, data={"voce": "AVV-01", "colonna": settings.COLLAUDO_COLONNA},
                      files={"file": ("a.png", _png(), "image/png")})
    body: dict[str, Any] = {"voce": "AVV-01", "colonna": settings.COLLAUDO_COLONNA}
    if path == "/esiti":  # un difetto, così `/pr` subito dopo ha una prova da collegare
        body |= {"esito": "difetto", "difetto": {"gravita": "medio"}}
    if path == "/verdetti":
        body = {"missione": "M02", "verdetto": "no", "colonna": settings.COLLAUDO_COLONNA}
    if path == "/pr":
        body = {"voce": "AVV-01", "prova": 1, "pr": 7}
    if path == "/giri":
        body = {}
    return c.post(f"{API}{path}", headers=headers, json=body)


def _events(text: str) -> list[dict[str, Any]]:
    out = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        fields: dict[str, Any] = {}
        for line in block.splitlines():
            if line.startswith(":") or ":" not in line:
                continue
            k, v = line.split(":", 1)
            fields[k] = v.removeprefix(" ")
        if "data" in fields:
            fields["data"] = json.loads(fields["data"])
        if fields and fields.get("event") != "cambiato":  # `cambiato` si prova in test_api_missions.py
            out.append(fields)
    return out


@pytest.mark.parametrize(("method", "path"), KEY_ROUTES + ADMIN_ROUTES)
def test_without_admin_401_403(client: TestClient, reg: Path, normal_user_token_headers: dict[str, str],
                               method: str, path: str) -> None:
    assert _call(client, method, path, {}).status_code == 401
    assert _call(client, method, path, normal_user_token_headers).status_code == 403


def test_admin_flow(client: TestClient, reg: Path, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    assert client.get(f"{API}/voci", headers=h).json() == {"giro": None, "voci": [], "gruppi": []}
    assert client.get(f"{API}/stato", headers=h).json() == {"giro": None, "stati": []}
    r = client.post(f"{API}/giri", headers=h, json={"nota": "primo"})
    assert r.status_code == 200 and r.json()["numero"] == 1
    voci = client.get(f"{API}/voci", headers=h).json()
    assert len(voci["voci"]) == 4 and voci["gruppi"][0]["id"] == "G01" and voci["giro"]["numero"] == 1
    assert client.post(f"{API}/inizio", headers=h, json={"voce": "AVV-05", "colonna": "capo"}).status_code == 200
    shot = client.post(f"{settings.API_V1_STR}/collaudo/screenshot", headers=h, data={"voce": "AVV-05", "colonna": "capo"},
                       files={"file": ("schermo.png", _png(), "image/png")})
    assert shot.status_code == 200, shot.text
    name = shot.json()["nome"]
    body = {"voce": "AVV-05", "colonna": "capo", "esito": "difetto", "nota": "Il processo resta vivo",
            "difetto": {"gravita": "grave", "causa": "app", "titolo": "Stallo", "pr": 134}, "screenshot": [name]}
    a = client.post(f"{API}/esiti", headers=h, json=body)
    assert a.status_code == 200, a.text
    assert a.json()["prova"] == 1 and a.json()["inizio_stimato"] is False
    stato = client.get(f"{API}/stato", headers=h).json()
    assert stato["stati"][0]["capo"]["nota"] == "Il processo resta vivo"
    storia = client.get(f"{API}/voci/AVV-05/storia", headers=h).json()
    assert [s["prova"] for s in storia] == [1]
    img = client.get(f"{API}/screenshot/1/AVV-05/{name}", headers=h)
    assert img.status_code == 200 and img.headers["content-type"] == "image/webp"
    assert img.headers["x-content-type-options"] == "nosniff"
    mon = client.get(f"{API}/monitor/1/AVV-05/1", headers=h)
    assert mon.status_code == 200 and mon.json()["parziale"] is False
    assert client.get(f"{API}/giri", headers=h).json()[0]["nota"] == "primo"
    assert client.get(f"{API}/stato?giro=1", headers=h).json()["giro"]["numero"] == 1
    assert client.get(f"{API}/stato?giro=9", headers=h).status_code == 404


def test_minimal_outcome_without_anything(client: TestClient, reg: Path, superuser_token_headers: dict[str, str]) -> None:
    client.post(f"{API}/giri", headers=superuser_token_headers, json={})
    a = client.post(f"{API}/esiti", headers=superuser_token_headers, json={"voce": "AVV-01", "colonna": "capo", "esito": "ok"})
    assert a.status_code == 200 and a.json()["inizio_stimato"] is True and a.json()["monitor_parziale"] is True


@pytest.mark.parametrize("path", ["/inizio", "/esiti", "/screenshot"])
def test_other_column_403(client: TestClient, reg: Path, superuser_token_headers: dict[str, str], path: str) -> None:
    client.post(f"{API}/giri", headers=superuser_token_headers, json={})
    h = superuser_token_headers
    if path == "/screenshot":
        r = client.post(f"{API}{path}", headers=h, data={"voce": "AVV-01", "colonna": "carlo"},
                        files={"file": ("a.png", _png(), "image/png")})
    else:
        r = client.post(f"{API}{path}", headers=h, json={"voce": "AVV-01", "colonna": "carlo", "esito": "ok"})
    assert r.status_code == 403 and "capo" in r.json()["detail"]


def test_unknown_item_422(client: TestClient, reg: Path, superuser_token_headers: dict[str, str]) -> None:
    client.post(f"{API}/giri", headers=superuser_token_headers, json={})
    r = client.post(f"{API}/esiti", headers=superuser_token_headers,
                    json={"voce": "ZZZ-99", "colonna": "capo", "esito": "ok"})
    assert r.status_code == 422 and "ZZZ-99" in r.json()["detail"] and "giro 1" in r.json()["detail"]


def test_no_round_409(client: TestClient, reg: Path, superuser_token_headers: dict[str, str]) -> None:
    r = client.post(f"{API}/esiti", headers=superuser_token_headers, json={"voce": "AVV-01", "colonna": "capo", "esito": "ok"})
    assert r.status_code == 409 and "primo giro" in r.json()["detail"]


def test_registry_unavailable_503_with_path(client: TestClient, reg: Path, tmp_path: Path,
                                            superuser_token_headers: dict[str, str],
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    blocker = tmp_path / "un-file"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setattr(settings, "COLLAUDO_DIR", str(blocker / "registro"))
    for method, path in [("GET", "/voci"), ("GET", "/stato"), ("GET", "/giri"), ("POST", "/giri")]:
        r = _call(client, method, path, superuser_token_headers)
        assert r.status_code == 503 and "non disponibile" in r.json()["detail"]
        assert str(blocker / "registro") in r.json()["detail"]
    cfg = client.get(f"{API}/config", headers=superuser_token_headers).json()
    assert cfg == {"colonna": "capo", "registro_disponibile": False, "registro": str(blocker / "registro"),
                   "messaggio": f"Registro del collaudo non disponibile: {blocker / 'registro'}"}


def test_busy_registry_503(client: TestClient, reg: Path, superuser_token_headers: dict[str, str],
                           monkeypatch: pytest.MonkeyPatch) -> None:
    client.post(f"{API}/giri", headers=superuser_token_headers, json={})

    def busy(*_: object, **__: object) -> None:
        raise collaudo.RegistryBusy()
    monkeypatch.setattr(collaudo, "record", busy)
    r = client.post(f"{API}/esiti", headers=superuser_token_headers, json={"voce": "AVV-01", "colonna": "capo", "esito": "ok"})
    assert r.status_code == 503 and "occupato" in r.json()["detail"]


def test_screenshot_errors(client: TestClient, reg: Path, superuser_token_headers: dict[str, str],
                           monkeypatch: pytest.MonkeyPatch) -> None:
    client.post(f"{API}/giri", headers=superuser_token_headers, json={})
    h, form = superuser_token_headers, {"voce": "AVV-01", "colonna": "capo"}
    fake = client.post(f"{API}/screenshot", headers=h, data=form, files={"file": ("finto.png", b"testo", "image/png")})
    assert fake.status_code == 415 and "PNG" in fake.json()["detail"]
    monkeypatch.setattr(route, "MAX_SHOT_BYTES", 100)
    big = client.post(f"{API}/screenshot", headers=h, data=form, files={"file": ("a.png", b"0" * 101, "image/png")})
    assert big.status_code == 413 and "10 MB" in big.json()["detail"]
    for bad in ["..%2Fgiro.json", "0123456789abcdef.png"]:
        assert client.get(f"{API}/screenshot/1/AVV-01/{bad}", headers=h).status_code == 404
    assert client.get(f"{API}/monitor/1/..%2F..%2Fx/1", headers=h).status_code in (404, 422)


def test_key_routes(local: TestClient, carlo_key: str, reg: Path) -> None:
    h = {collaudo.KEY_HEADER: carlo_key}
    assert local.post(f"{API}/giri", headers=h, json={}).status_code == 200
    for method, path in KEY_ROUTES:
        r = _call(local, method, path, h)
        assert r.status_code == 200, (path, r.text)
    for method, path in ADMIN_ROUTES:  # chiave valida su una rotta non ammessa
        assert _call(local, method, path, h).status_code == 401, path


def test_key_wrong_or_from_other_host(local: TestClient, client: TestClient, carlo_key: str, reg: Path) -> None:
    assert local.get(f"{API}/voci", headers={collaudo.KEY_HEADER: carlo_key + "x"}).status_code == 401
    assert client.get(f"{API}/voci", headers={collaudo.KEY_HEADER: carlo_key}).status_code == 401  # host «testclient»
    remote = TestClient(app, client=("192.168.1.20", 50000))
    assert remote.get(f"{API}/voci", headers={collaudo.KEY_HEADER: carlo_key}).status_code == 401


def test_key_never_valid_on_capo_server(local: TestClient, carlo_key: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "COLLAUDO_COLONNA", "capo")
    assert local.get(f"{API}/voci", headers={collaudo.KEY_HEADER: carlo_key}).status_code == 401


def test_key_written_only_by_carlo_server(reg: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    collaudo.write_key()
    assert not (reg / key.KEY_FILE).exists()
    monkeypatch.setattr(settings, "COLLAUDO_COLONNA", "carlo")
    collaudo.write_key()
    first = (reg / key.KEY_FILE).read_text(encoding="utf-8")
    collaudo.write_key()
    second = (reg / key.KEY_FILE).read_text(encoding="utf-8")
    assert len(first) >= 40 and first != second
    assert not collaudo.key_ok(first, "127.0.0.1") and collaudo.key_ok(second, "127.0.0.1")
    assert [p.name for p in reg.iterdir() if p.name.startswith(key.KEY_FILE)] == [key.KEY_FILE]  # nessun .tmp


def test_key_written_at_startup(reg: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "COLLAUDO_COLONNA", "carlo")
    with TestClient(app):
        assert (reg / key.KEY_FILE).exists()


def test_stato_with_key_hides_notes_and_titles(local: TestClient, carlo_key: str,
                                               superuser_token_headers: dict[str, str]) -> None:
    h = {collaudo.KEY_HEADER: carlo_key}
    local.post(f"{API}/giri", headers=h, json={"nota": "nota del giro"})
    local.post(f"{API}/esiti", headers=h, json={"voce": "AVV-01", "colonna": "carlo", "esito": "difetto",
                                                "nota": "segreta", "difetto": {"titolo": "titolo segreto", "pr": 7}})
    stato = local.get(f"{API}/stato", headers=h).json()
    a = stato["stati"][0]["carlo"]
    assert a["nota"] is None and a["difetto"] == {"gravita": None, "causa": None, "titolo": None, "pr": 7}
    assert stato["giro"]["nota"] is None and "segret" not in json.dumps(stato, ensure_ascii=False)
    full = local.get(f"{API}/stato", headers=superuser_token_headers).json()
    assert full["stati"][0]["carlo"]["nota"] == "segreta"


def test_stream_sends_rows_then_resumes(client: TestClient, reg: Path, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    r = collaudo.open_round(None)
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-02", esito="ok"))
    events = _events(client.get(f"{API}/stream", headers=h).text)
    assert [e["event"] for e in events] == ["esito", "esito"]
    assert [e["data"]["voce"] for e in events] == ["AVV-01", "AVV-02"]
    first_id = events[0]["id"]
    assert first_id.startswith(f"{r.numero}:")
    rest = _events(client.get(f"{API}/stream", headers={**h, "Last-Event-ID": first_id}).text)
    assert [e["data"]["voce"] for e in rest] == ["AVV-02"]
    none = _events(client.get(f"{API}/stream", headers={**h, "Last-Event-ID": events[1]["id"]}).text)
    assert none == []


@pytest.mark.parametrize("last", ["1:999999", "2:0", "1:5", "rotto", "1:-3", "1:" + "9" * 40])
def test_stream_resets_on_stale_id(client: TestClient, reg: Path, superuser_token_headers: dict[str, str],
                                   last: str) -> None:
    collaudo.open_round(None)
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    events = _events(client.get(f"{API}/stream", headers={**superuser_token_headers, "Last-Event-ID": last}).text)
    assert [e["event"] for e in events] == ["azzera", "esito"]


def test_stream_new_round_resets(client: TestClient, reg: Path, superuser_token_headers: dict[str, str]) -> None:
    collaudo.open_round(None)
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    old = _events(client.get(f"{API}/stream", headers=superuser_token_headers).text)[-1]["id"]
    r2 = collaudo.open_round(None)
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-02", esito="ok"))
    events = _events(client.get(f"{API}/stream", headers={**superuser_token_headers, "Last-Event-ID": old}).text)
    assert [e["event"] for e in events] == ["azzera", "esito"] and events[1]["id"].startswith(f"{r2.numero}:")


def test_stream_reset_on_empty_new_round_is_not_repeated(client: TestClient, reg: Path,
                                                          superuser_token_headers: dict[str, str]) -> None:
    collaudo.open_round(None)
    collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok"))
    old = _events(client.get(f"{API}/stream", headers=superuser_token_headers).text)[-1]["id"]
    r2 = collaudo.open_round(None)  # giro nuovo, ancora vuoto
    events = _events(client.get(f"{API}/stream", headers={**superuser_token_headers, "Last-Event-ID": old}).text)
    assert events == [{"event": "azzera", "id": f"{r2.numero}:0", "data": {}}]
    again = _events(client.get(f"{API}/stream", headers={**superuser_token_headers, "Last-Event-ID": events[0]["id"]}).text)
    assert again == []


def test_stream_without_round_is_quiet(client: TestClient, reg: Path, superuser_token_headers: dict[str, str]) -> None:
    assert _events(client.get(f"{API}/stream", headers=superuser_token_headers).text) == []


def test_config(client: TestClient, reg: Path, superuser_token_headers: dict[str, str]) -> None:
    cfg = client.get(f"{API}/config", headers=superuser_token_headers).json()
    assert cfg == {"colonna": "capo", "registro_disponibile": True, "registro": str(reg), "messaggio": None}
