"""API dell'importazione nel profilo (T13): anteprima senza salvare, conferma per sostituire, export Europass."""

import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from searchjob.api.routes import profile_import
from searchjob.core import files
from searchjob.core.config import settings
from searchjob.core.vault import vault
from tests.profiles.test_imports import EUROPASS, linkedin_zip

API = settings.API_V1_STR


def _profile(client: TestClient, h: dict[str, str]) -> str:
    return str(client.post(f"{API}/profiles/", json={"name": f"Imp {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"])


def _sheet(client: TestClient, h: dict[str, str], pid: str) -> dict:  # type: ignore[type-arg]
    return client.get(f"{API}/profiles/{pid}", headers=h).json().get("sheet") or {}


def test_preview_saves_nothing_then_apply_only_chosen(client: TestClient,
                                                       normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    pid = _profile(client, h)
    r = client.post(f"{API}/profiles/{pid}/import", headers=h,
                    files={"file": ("Basic_LinkedInDataExport.zip", linkedin_zip(), "application/zip")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["format"] == "linkedin" and {i["status"] for i in body["items"]} == {"nuovo"}
    assert not _sheet(client, h, pid).get("work")  # l'anteprima non salva nulla
    skills = [i for i in body["items"] if i["path"] == "skills"]
    r = client.post(f"{API}/profiles/{pid}/import/apply", headers=h,
                    json={"format": "linkedin", "choices": [{"path": s["path"], "value": s["value"]} for s in skills]})
    assert r.status_code == 200, r.text
    assert r.json()["summary"] == {"added": 2, "replaced": 0, "skipped": 0}
    sheet = _sheet(client, h, pid)
    assert [s["name"] for s in sheet["skills"]] == ["Gestione magazzino", "Muletto"]
    assert sheet["skills"][0]["source"] == {"manual": False, "origin": "linkedin"} and not sheet.get("work")


def test_conflict_needs_confirmation(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    pid = _profile(client, h)
    client.post(f"{API}/profiles/{pid}/sheet/work/items", headers=h,
                json={"value": {"name": "Logistica Finta Srl", "position": "Operaio"}})
    preview = client.post(f"{API}/profiles/{pid}/import", headers=h,
                          files={"file": ("x.zip", linkedin_zip(only=["Positions.csv"]), "application/zip")}).json()
    work = next(i for i in preview["items"] if i["value"].get("name") == "Logistica Finta Srl")
    assert work["status"] == "conflitto" and work["current"]["position"] == "Operaio"
    choice = {"path": "work", "value": work["value"]}
    r = client.post(f"{API}/profiles/{pid}/import/apply", headers=h, json={"format": "linkedin", "choices": [choice]})
    assert r.json()["summary"]["skipped"] == 1 and _sheet(client, h, pid)["work"][0]["position"] == "Operaio"
    r = client.post(f"{API}/profiles/{pid}/import/apply", headers=h,
                    json={"format": "linkedin", "choices": [{**choice, "replace": True}]})
    assert r.json()["summary"]["replaced"] == 1
    assert _sheet(client, h, pid)["work"][0]["position"] == "Capo magazzino"


def test_unsupported_file_and_bad_section(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    pid = _profile(client, h)
    r = client.post(f"{API}/profiles/{pid}/import", headers=h, files={"file": ("cv.docx", b"x", "application/zip")})
    assert r.status_code == 422 and "Formato" in r.json()["detail"]
    r = client.post(f"{API}/profiles/{pid}/import/apply", headers=h,
                    json={"format": "europass", "choices": [{"path": "disponibilita", "value": {"x": 1}}]})
    assert r.status_code == 422


def test_europass_import_and_export(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    pid = _profile(client, h)
    empty = client.get(f"{API}/profiles/{pid}/europass.xml", headers=h)  # scheda vuota: XML valido lo stesso
    assert empty.status_code == 200 and b"<Candidate" in empty.content
    preview = client.post(f"{API}/profiles/{pid}/import", headers=h, files={
        "file": ("cv.xml", (EUROPASS / "candidate.xml").read_bytes(), "application/xml")}).json()
    assert preview["format"] == "europass"
    choices = [{"path": i["path"], "value": i["value"]} for i in preview["items"]]
    client.post(f"{API}/profiles/{pid}/import/apply", headers=h, json={"format": "europass", "choices": choices})
    r = client.get(f"{API}/profiles/{pid}/europass.xml", headers=h)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
    assert "attachment" in r.headers["content-disposition"] and b"Meccanica Finta Srl" in r.content


def test_edc_preview_saves_nothing_documents_keep_it(client: TestClient, normal_user_token_headers: dict[str, str],
                                                     tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    h = normal_user_token_headers
    pid = _profile(client, h)
    edc = (EUROPASS / "edc.json").read_bytes()
    r = client.post(f"{API}/profiles/{pid}/import", headers=h, files={"file": ("corso.json", edc, "application/json")})
    assert r.status_code == 200, r.text
    assert r.json()["format"] == "edc" and r.json()["items"] == [] and "Documenti" in r.json()["notes"][0]
    assert client.get(f"{API}/profiles/{pid}/documents", headers=h).json() == []  # l'anteprima non salva nulla
    r = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[("files", ("corso.json", edc, "application/json"))])
    assert r.status_code == 200, r.text  # la conferma passa dalla rotta dei Documenti
    assert len(client.get(f"{API}/profiles/{pid}/documents", headers=h).json()) == 1


def test_import_too_big_is_refused_while_reading(client: TestClient, normal_user_token_headers: dict[str, str],
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(profile_import, "MAX_IMPORT", 1000)
    monkeypatch.setattr(profile_import, "CHUNK", 256)
    h = normal_user_token_headers
    pid = _profile(client, h)
    r = client.post(f"{API}/profiles/{pid}/import", headers=h, files={"file": ("cv.xml", b"x" * 1001, "application/xml")})
    assert r.status_code == 413 and "troppo grande" in r.json()["detail"]


def test_broken_zip_is_422_not_500(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    pid = _profile(client, h)
    bad = linkedin_zip(only=["Profile.csv"]).replace(b"Magazziniere", b"Magazzinierx", 1)
    r = client.post(f"{API}/profiles/{pid}/import", headers=h, files={"file": ("x.zip", bad, "application/zip")})
    assert r.status_code == 422 and "rovinato" in r.json()["detail"]


def test_linkedin_zip_in_documents_points_to_import(client: TestClient, normal_user_token_headers: dict[str, str],
                                                    tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    h = normal_user_token_headers
    pid = _profile(client, h)
    r = client.post(f"{API}/profiles/{pid}/documents", headers=h,
                    files=[("files", ("nota.txt", b"Patente B dal 2005", "text/plain")),  # prima dello ZIP: non resta
                           ("files", ("Basic_LinkedInDataExport.zip", linkedin_zip(), "application/zip"))])
    assert r.status_code == 422 and "Importa da LinkedIn o Europass" in r.json()["detail"]
    assert client.get(f"{API}/profiles/{pid}/documents", headers=h).json() == []
