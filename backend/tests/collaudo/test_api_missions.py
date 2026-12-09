"""Rotte delle missioni (spec missioni-collaudo, «Rotte»): codici di `/verdetti`, `/pr` ed `/esiti`, giro passato
fermo, `pr.jsonl` anche in `/stato`, privacy con la chiave e da amministratore, evento `cambiato` senza testi,
`/inizio` con `se_manca`, `/missioni` appena acceso con il git finto."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from searchjob import collaudo
from searchjob.api.routes import collaudo as route
from searchjob.collaudo import evidence, key
from searchjob.core.config import settings
from searchjob.main import app

API = f"{settings.API_V1_STR}/collaudo"
SPY_TITLE = "SPIA-titolo-7f3a"
SPY_VERDICT = "SPIA-verdetto-91c2"


@pytest.fixture(autouse=True)
def _fast_stream(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(route, "STREAM_SECONDS", 0.3)
    monkeypatch.setattr(route, "POLL_SECONDS", 0.05)


@pytest.fixture
def admin(client: TestClient, reg: Path, superuser_token_headers: dict[str, str]) -> tuple[TestClient, dict[str, str]]:
    """Server del capo, amministratore, con un giro aperto."""
    assert client.post(f"{API}/giri", headers=superuser_token_headers, json={}).status_code == 200
    return client, superuser_token_headers


@pytest.fixture
def by_key(reg: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, dict[str, str]]:
    """Server di Carlo con la chiave locale, con un giro aperto."""
    monkeypatch.setattr(settings, "COLLAUDO_COLONNA", "carlo")
    collaudo.write_key()
    h = {collaudo.KEY_HEADER: (reg / key.KEY_FILE).read_text(encoding="utf-8")}
    local = TestClient(app, client=("127.0.0.1", 50125))
    assert local.post(f"{API}/giri", headers=h, json={}).status_code == 200
    return local, h


def _events(text: str) -> list[dict[str, Any]]:
    out = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        fields: dict[str, Any] = {}
        for line in block.splitlines():
            if ":" in line and not line.startswith(":"):
                k, v = line.split(":", 1)
                fields[k] = v.removeprefix(" ")
        if "data" in fields:
            fields["data"] = json.loads(fields["data"])
        if fields:
            out.append(fields)
    return out


def _mission(body: dict[str, Any], mission_id: str) -> dict[str, Any]:
    return next(m for m in body["missioni"] if m["missione"]["id"] == mission_id)


def test_verdict_codes(admin: tuple[TestClient, dict[str, str]]) -> None:
    c, h = admin
    other = c.post(f"{API}/verdetti", headers=h, json={"missione": "M01", "verdetto": "no", "colonna": "carlo"})
    assert other.status_code == 403
    early = c.post(f"{API}/verdetti", headers=h, json={"missione": "M01", "verdetto": "si", "colonna": "capo"})
    assert early.status_code == 422 and "M01" in early.json()["detail"]
    unknown = c.post(f"{API}/verdetti", headers=h, json={"missione": "M99", "verdetto": "no", "colonna": "capo"})
    assert unknown.status_code == 422
    assert c.post(f"{API}/verdetti", headers=h, json={"missione": "M01", "verdetto": "no", "colonna": "capo"}).is_success
    m01 = _mission(c.get(f"{API}/missioni", headers=h).json(), "M01")
    assert m01["stato"] == "fallita" and m01["gruppo"] == "fallite"


def test_refusals_cite_only_ids(admin: tuple[TestClient, dict[str, str]]) -> None:
    """403 e 422 citano solo gli id: la nota del verdetto non torna mai nella risposta, nemmeno troppo lunga."""
    c, h = admin
    base = {"missione": "M01", "nota": SPY_VERDICT}
    other = c.post(f"{API}/verdetti", headers=h, json=base | {"verdetto": "no", "colonna": "carlo"})
    refused = c.post(f"{API}/verdetti", headers=h, json=base | {"verdetto": "si", "colonna": "capo"})
    too_long = c.post(f"{API}/verdetti", headers=h,
                      json=base | {"verdetto": "no", "colonna": "capo", "nota": SPY_VERDICT + "x" * 2000})
    assert (other.status_code, refused.status_code, too_long.status_code) == (403, 422, 422)
    for res in (other, refused, too_long):
        assert SPY_VERDICT not in res.text
    assert too_long.json()["detail"][0]["loc"] == ["body", "nota"]


def test_tester_outside_chi_422(by_key: tuple[TestClient, dict[str, str]]) -> None:
    local, h = by_key  # M01 è solo del capo: Carlo non la giudica
    res = local.post(f"{API}/verdetti", headers=h, json={"missione": "M01", "verdetto": "no", "colonna": "carlo"})
    assert res.status_code == 422


def test_record_with_mission_codes(admin: tuple[TestClient, dict[str, str]], reg: Path) -> None:
    c, h = admin
    no_step = c.post(f"{API}/esiti", headers=h, json={"voce": "AVV-02", "esito": "ok", "colonna": "capo",
                                                     "missione": "M01"})
    other_column = c.post(f"{API}/esiti", headers=h, json={"voce": "DOC-10", "esito": "ok", "colonna": "capo",
                                                          "missione": "M02"})
    assert no_step.status_code == 422 and other_column.status_code == 422
    ok = c.post(f"{API}/esiti", headers=h, json={"voce": "AVV-05", "esito": "ok", "colonna": "capo",
                                                "missione": "M03", "giro": 1})
    assert ok.is_success
    r = collaudo.current_round()
    assert r is not None
    lines = (reg / "giri" / r.cartella / "passi.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(x) for x in lines] == [{"voce": "AVV-05", "prova": 1, "missione": "M03"}]


def test_past_round_is_frozen(admin: tuple[TestClient, dict[str, str]]) -> None:
    c, h = admin
    defect = {"voce": "AVV-01", "esito": "difetto", "colonna": "capo", "difetto": {"gravita": "grave"}}
    assert c.post(f"{API}/esiti", headers=h, json=defect).is_success
    assert c.post(f"{API}/giri", headers=h, json={}).is_success  # giro 2: il giro 1 è passato
    late = {"voce": "AVV-01", "esito": "ok", "colonna": "capo", "giro": 1}
    assert c.post(f"{API}/esiti", headers=h, json=late).status_code == 409
    verdict = {"missione": "M01", "verdetto": "no", "colonna": "capo", "giro": 1}
    assert c.post(f"{API}/verdetti", headers=h, json=verdict).status_code == 409
    assert c.post(f"{API}/pr", headers=h, json={"voce": "AVV-01", "prova": 1, "pr": 7, "giro": 1}).status_code == 409


def test_pr_link_codes_and_last_row_wins(admin: tuple[TestClient, dict[str, str]]) -> None:
    c, h = admin
    assert c.post(f"{API}/esiti", headers=h, json={"voce": "AVV-01", "esito": "ok", "colonna": "capo"}).is_success
    assert c.post(f"{API}/pr", headers=h, json={"voce": "AVV-01", "prova": 1, "pr": 7}).status_code == 422
    assert c.post(f"{API}/pr", headers=h, json={"voce": "AVV-01", "prova": 9, "pr": 7}).status_code == 422
    defect = {"voce": "AVV-02", "esito": "difetto", "colonna": "capo", "difetto": {"gravita": "medio", "pr": 5}}
    assert c.post(f"{API}/esiti", headers=h, json=defect).is_success
    assert c.post(f"{API}/pr", headers=h, json={"voce": "AVV-02", "prova": 1, "pr": 7}).is_success

    def pr_in_state() -> Any:
        stati = c.get(f"{API}/stato", headers=h).json()["stati"]
        return next(s for s in stati if s["voce"] == "AVV-02")["capo"]["difetto"]["pr"]

    def pr_in_missions() -> Any:
        return _mission(c.get(f"{API}/missioni", headers=h).json(), "M02")["passi"][0]["pr"]

    assert pr_in_state() == 7 and pr_in_missions() == 7
    assert c.post(f"{API}/pr", headers=h, json={"voce": "AVV-02", "prova": 1, "pr": None}).is_success
    assert pr_in_state() is None and pr_in_missions() is None  # `pr: null` scollega


def test_key_hides_titles_and_notes(by_key: tuple[TestClient, dict[str, str]], client: TestClient,
                                    superuser_token_headers: dict[str, str]) -> None:
    local, h = by_key
    defect = {"voce": "DOC-10", "esito": "difetto", "colonna": "carlo", "nota": "nota della prova",
              "difetto": {"gravita": "grave", "titolo": SPY_TITLE}}
    assert local.post(f"{API}/esiti", headers=h, json=defect).is_success
    verdict = local.post(f"{API}/verdetti", headers=h,
                         json={"missione": "M02", "verdetto": "no", "nota": SPY_VERDICT, "colonna": "carlo"})
    assert verdict.is_success and verdict.json()["nota"] is None
    with_key = local.get(f"{API}/missioni", headers=h).text + local.get(f"{API}/missioni?giro=1", headers=h).text
    as_admin = client.get(f"{API}/missioni", headers=superuser_token_headers).text
    for spy in (SPY_TITLE, SPY_VERDICT, "nota della prova"):
        assert spy not in with_key
    assert SPY_TITLE in as_admin and SPY_VERDICT in as_admin
    assert "nota della prova" not in as_admin  # la nota della prova resta nella scheda della voce
    step = _mission(json.loads(local.get(f"{API}/missioni", headers=h).text), "M02")["passi"][1]
    assert step["gravita"] == "grave" and step["titolo"] is None and step["esito"] == "difetto"


def test_changed_events_have_no_text(admin: tuple[TestClient, dict[str, str]]) -> None:
    c, h = admin
    defect = {"voce": "AVV-02", "esito": "difetto", "colonna": "capo", "nota": SPY_VERDICT,
              "difetto": {"gravita": "grave", "titolo": SPY_TITLE}}
    assert c.post(f"{API}/esiti", headers=h, json=defect).is_success
    assert c.post(f"{API}/verdetti", headers=h,
                  json={"missione": "M02", "verdetto": "no", "nota": SPY_VERDICT, "colonna": "capo"}).is_success
    changed = [e for e in _events(c.get(f"{API}/stream", headers=h).text) if e.get("event") == "cambiato"]
    assert {e["data"]["cosa"] for e in changed} == {"voci", "missioni", "verdetti", "pr", "git"}
    for e in changed:
        assert set(e["data"]) == {"cosa", "versione"} and "id" not in e
    sent = json.dumps(changed, ensure_ascii=False)
    assert SPY_TITLE not in sent and SPY_VERDICT not in sent
    assert collaudo.git._streams == 0  # stream finito: il contatore torna a zero (niente fetch senza finestra)


def test_changed_follows_a_new_mission_in_the_repo(admin: tuple[TestClient, dict[str, str]], docs: Path,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    c, h = admin
    monkeypatch.setattr(route, "STREAM_SECONDS", 1.0)
    seen: list[str] = []
    original = route._changes

    def spy(previous: dict[str, str], retry: bool) -> tuple[dict[str, str], list[str], bool]:
        if previous and not seen:  # dopo il primo giro del flusso il repo cambia
            seen.append("x")
            data = json.loads((docs / "missioni.json").read_text(encoding="utf-8"))
            data.append({**data[0], "id": "M09"})
            (docs / "missioni.json").write_text(json.dumps(data), encoding="utf-8")
        return original(previous, retry)

    monkeypatch.setattr(route, "_changes", spy)
    changed = [e["data"]["cosa"] for e in _events(c.get(f"{API}/stream", headers=h).text) if e.get("event") == "cambiato"]
    assert changed.count("missioni") >= 2
    r = collaudo.current_round()
    assert r is not None and "M09" in {m.id for m in collaudo.missions(r)}
    assert (Path(settings.COLLAUDO_DIR) / "giri" / r.cartella / "aggiunte.jsonl").exists()


def test_begin_if_missing_keeps_start(admin: tuple[TestClient, dict[str, str]]) -> None:
    c, h = admin
    body = {"voce": "AVV-01", "colonna": "capo", "se_manca": True}
    first = c.post(f"{API}/inizio", headers=h, json=body).json()["inizio"]
    assert c.post(f"{API}/inizio", headers=h, json=body).json()["inizio"] == first
    forced = c.post(f"{API}/inizio", headers=h, json={**body, "se_manca": False}).json()["inizio"]
    assert forced != first
    old = datetime.now(UTC) - timedelta(minutes=31)
    evidence._starts[("capo", "AVV-01")] = (old, None)  # noqa: SLF001 - inizio abbandonato da più di 30 minuti
    moved = c.post(f"{API}/inizio", headers=h, json=body).json()["inizio"]
    assert datetime.fromisoformat(moved) > old + timedelta(minutes=30)


def test_missions_right_after_start_with_fake_git(admin: tuple[TestClient, dict[str, str]], tmp_path: Path,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    c, h = admin
    fake = tmp_path / "git-finto.json"
    fake.write_text(json.dumps({"unite": {"134": "github"}, "novita": 2}), encoding="utf-8")
    monkeypatch.setattr(settings, "COLLAUDO_GIT_FINTO", str(fake))
    defect = {"voce": "AVV-02", "esito": "difetto", "colonna": "capo", "difetto": {"gravita": "grave", "pr": 134}}
    assert c.post(f"{API}/esiti", headers=h, json=defect).is_success
    m02 = _mission(c.get(f"{API}/missioni", headers=h).json(), "M02")
    assert m02["stato"] == "da_riprovare" and m02["passi"][0]["pr_unita"] == "github"
    assert c.get(f"{API}/git", headers=h).json() == {"unite": {"134": "github"}, "novita": 2, "riavvia": False,
                                                    "da_riavviare": []}
    fake.write_text(json.dumps({"unite": {"134": "qui"}, "novita": None}), encoding="utf-8")
    assert c.get(f"{API}/git", headers=h).json()["unite"] == {"134": "qui"}
    m02 = _mission(c.get(f"{API}/missioni", headers=h).json(), "M02")
    assert m02["gruppo"] == "tocca_a_te" and m02["passi"][0]["di_turno"] is True
    fake.unlink()
    assert c.get(f"{API}/git", headers=h).json() == {"unite": {}, "novita": None, "riavvia": False,
                                                    "da_riavviare": []}


def test_no_round_and_past_round_without_missions(client: TestClient, reg: Path,
                                                   superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    assert client.get(f"{API}/missioni", headers=h).json() == {"giro": None, "colonna": "capo", "missioni": []}
    assert client.get(f"{API}/missioni?giro=4", headers=h).status_code == 404
