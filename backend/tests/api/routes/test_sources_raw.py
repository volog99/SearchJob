"""Dati grezzi delle fonti (spec js-formati §6): elenco, download in JSON o HAR e cancellazione, solo per il
proprietario del profilo (nemmeno l'amministratore vede i dati grezzi di un altro). Dati finti."""

import os
import time
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.api.routes import sources_raw
from searchjob.core.config import settings
from searchjob.jobs import rawdata, render
from searchjob.jobs.models import Source

API = settings.API_V1_STR


@pytest.fixture(autouse=True)
def raw_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(rawdata, "RAW_DIR", tmp_path / "grezzi")
    return tmp_path / "grezzi"


def _source(client: TestClient, h: dict[str, str], db: Session, *, saved: bool = True) -> tuple[str, Source]:
    pid = client.post(f"{API}/profiles/", json={"name": f"Grezzi {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    src = Source(profile_id=uuid.UUID(pid), kind="recipe_page", name="Ditta Finta",
                 config={"url": "https://ditta-finta.it/lavora", "serve_js": True})
    db.add(src)
    db.commit()
    if saved:
        rawdata.RawRun(src.id).add("https://ditta-finta.it/lavora", render.Rendered(
            html="<p>Magazziniere. Referente: Mario Rossi</p>", status=200)).flush()
    return pid, src


@pytest.mark.parametrize("fmt", ["json", "har"])
def test_corrupted_file_is_not_found(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                                     raw_dir: Path, fmt: str) -> None:
    h = normal_user_token_headers
    _, src = _source(client, h, db)
    (raw_dir / src.id.hex / rawdata.FILE_NAME).write_bytes(b'{"format": "searchjob-dati-grezzi", "pages": [1')
    r = client.get(f"{API}/sources/{src.id}/raw", params={"fmt": fmt}, headers=h)
    assert r.status_code == 404 and r.json()["detail"] == sources_raw.NOT_FOUND
    (raw_dir / src.id.hex / rawdata.FILE_NAME).write_bytes(b'{"format": "searchjob-dati-grezzi", "pages": [1, "x"]}')
    r = client.get(f"{API}/sources/{src.id}/raw", params={"fmt": "har"}, headers=h)
    assert r.status_code == 404  # pagine scritte male: niente errore 500 nel HAR


def test_owner_lists_downloads_and_deletes(client: TestClient, normal_user_token_headers: dict[str, str],
                                           db: Session) -> None:
    h = normal_user_token_headers
    pid, src = _source(client, h, db)
    _, other = _source(client, h, db, saved=False)
    listed = client.get(f"{API}/profiles/{pid}/sources/raw", headers=h)
    assert listed.status_code == 200
    assert [r["source_id"] for r in listed.json()] == [str(src.id)] and listed.json()[0]["size"] > 0
    got = client.get(f"{API}/sources/{src.id}/raw", headers=h)
    assert got.status_code == 200 and "attachment" in got.headers["content-disposition"]
    assert got.headers["content-disposition"].endswith('.json"')
    body = got.json()
    assert body["pages"][0]["html"].startswith("<p>Magazziniere") and "Mario Rossi" not in got.text
    har = client.get(f"{API}/sources/{src.id}/raw", params={"fmt": "har"}, headers=h)
    assert har.status_code == 200 and har.json()["log"]["version"] == "1.2"
    assert har.headers["content-disposition"].endswith('.har"')
    assert client.get(f"{API}/sources/{other.id}/raw", headers=h).status_code == 404
    assert client.delete(f"{API}/sources/{src.id}/raw", headers=h).status_code == 200
    assert client.get(f"{API}/sources/{src.id}/raw", headers=h).status_code == 404
    assert client.get(f"{API}/profiles/{pid}/sources/raw", headers=h).json() == []


def test_other_user_and_admin_cannot_see_them(client: TestClient, normal_user_token_headers: dict[str, str],
                                              superuser_token_headers: dict[str, str], db: Session) -> None:
    pid, src = _source(client, normal_user_token_headers, db)
    admin = superuser_token_headers  # l'amministratore non è il proprietario del profilo
    assert client.get(f"{API}/profiles/{pid}/sources/raw", headers=admin).status_code == 404
    assert client.get(f"{API}/sources/{src.id}/raw", headers=admin).status_code == 404
    assert client.get(f"{API}/sources/{src.id}/raw", params={"fmt": "har"}, headers=admin).status_code == 404
    assert client.delete(f"{API}/sources/{src.id}/raw", headers=admin).status_code == 404
    other_pid, other = _source(client, superuser_token_headers, db)
    h = normal_user_token_headers
    assert client.get(f"{API}/profiles/{other_pid}/sources/raw", headers=h).status_code == 404
    assert client.get(f"{API}/sources/{other.id}/raw", headers=h).status_code == 404
    assert client.delete(f"{API}/sources/{other.id}/raw", headers=h).status_code == 404
    assert rawdata.info(src.id) is not None and rawdata.info(other.id) is not None
    assert client.get(f"{API}/sources/{uuid.uuid4()}/raw", headers=h).status_code == 404


def test_expired_data_is_gone(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                              raw_dir: Path) -> None:
    h = normal_user_token_headers
    pid, src = _source(client, h, db)
    week = time.time() - rawdata.KEEP_SECONDS - 60
    os.utime(raw_dir / src.id.hex / rawdata.FILE_NAME, (week, week))
    assert client.get(f"{API}/profiles/{pid}/sources/raw", headers=h).json() == []
    assert client.get(f"{API}/sources/{src.id}/raw", headers=h).status_code == 404
    assert not (raw_dir / src.id.hex).exists()


def test_empty_profile_and_wrong_format(client: TestClient, normal_user_token_headers: dict[str, str],
                                        db: Session) -> None:
    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": "Vuoto"}, headers=h).json()["id"]
    assert client.get(f"{API}/profiles/{pid}/sources/raw", headers=h).json() == []
    _, src = _source(client, h, db)
    assert client.get(f"{API}/sources/{src.id}/raw", params={"fmt": "../x"}, headers=h).status_code == 422


def test_deleting_the_source_deletes_its_raw_data(client: TestClient, normal_user_token_headers: dict[str, str],
                                                  db: Session) -> None:
    h = normal_user_token_headers
    _, src = _source(client, h, db)
    assert client.delete(f"{API}/sources/{src.id}", headers=h).status_code == 200
    assert rawdata.info(src.id) is None
