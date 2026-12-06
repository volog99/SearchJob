"""Note e titoli del registro (possono avere dati personali) non arrivano a log, Monitor né allo script con la chiave."""

import json
import logging
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from searchjob import collaudo, monitor
from searchjob.api.routes import collaudo as route
from searchjob.collaudo import key
from searchjob.core.config import settings
from searchjob.main import app

API = f"{settings.API_V1_STR}/collaudo"
SPY_NOTE = "SPIA-nota-Mario-Rossi-3H8"
SPY_TITLE = "SPIA-titolo-Via-Roma-9P1"
SPY_ROUND = "SPIA-giro-5T2"


@pytest.fixture(autouse=True)
def _clean(monkeypatch: pytest.MonkeyPatch) -> Generator[None]:
    monkeypatch.setattr(route, "STREAM_SECONDS", 0.2)
    monkeypatch.setattr(route, "POLL_SECONDS", 0.05)
    monitor.clear()
    yield
    monitor.clear()


def test_spy_strings_stay_in_registry(reg: Path, client: TestClient, superuser_token_headers: dict[str, str],
                                      monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    monkeypatch.setattr(settings, "COLLAUDO_COLONNA", "carlo")
    collaudo.write_key()
    secret = (reg / key.KEY_FILE).read_text(encoding="utf-8")
    local = TestClient(app, client=("127.0.0.1", 50124))
    h = {collaudo.KEY_HEADER: secret}
    assert local.post(f"{API}/giri", headers=h, json={"nota": SPY_ROUND}).status_code == 200
    body = {"voce": "AVV-05", "colonna": "carlo", "esito": "difetto", "nota": SPY_NOTE,
            "difetto": {"gravita": "grave", "causa": "app", "titolo": SPY_TITLE, "pr": 134}}
    assert local.post(f"{API}/esiti", headers=h, json=body).status_code == 200
    too_long = {**body, "nota": SPY_NOTE * 200}
    assert local.post(f"{API}/esiti", headers=h, json=too_long).status_code == 422
    unknown = {**body, "voce": "ZZZ-99"}
    assert local.post(f"{API}/esiti", headers=h, json=unknown).status_code == 422
    r = collaudo.current_round()
    assert r is not None
    with (reg / "giri" / r.cartella / "esiti.jsonl").open("ab") as f:
        f.write(f'{{"nota": "{SPY_NOTE}" rotta\n'.encode())

    by_key = "\n".join([local.get(f"{API}/stato", headers=h).text, local.get(f"{API}/voci", headers=h).text,
                        local.get(f"{API}/voci?giro=1", headers=h).text, local.get(f"{API}/stato?giro=1", headers=h).text])
    assert local.get(f"{API}/giri", headers=h).status_code == 401  # l'elenco dei giri non è per la chiave
    full = client.get(f"{API}/stato", headers=superuser_token_headers).text
    stream = client.get(f"{API}/stream", headers=superuser_token_headers).text
    buffer = json.dumps([e.model_dump(mode="json") for e in monitor.since(None)[1]], ensure_ascii=False)

    assert SPY_NOTE in full and SPY_TITLE in full and SPY_NOTE in stream  # l'amministratore li vede
    by_key += local.post(f"{API}/giri", headers=h, json={"nota": SPY_ROUND}).text  # giro nuovo: la nota non torna
    for spy in (SPY_NOTE, SPY_TITLE, SPY_ROUND):
        assert spy not in by_key, spy
        assert spy not in buffer, spy
        assert spy not in caplog.text, spy
    assert secret not in caplog.text and secret not in buffer
    assert "illeggibile" in caplog.text  # l'avviso della riga rotta c'è, senza contenuto
