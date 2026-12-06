"""R6 (F43): testo semplice del CV, Duplica ed Elimina delle versioni generate."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core import files
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.cv.models import GeneratedCV
from searchjob.documents.models import Document
from searchjob.profiles.models import Profile

API = settings.API_V1_STR
SHEET = {"basics": {"name": "Marco Bianchi", "label": "Carrellista", "summary": "Carrellista con patentino"},
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03",
                   "highlights": ["Carico e scarico merci"]}],
         "languages": [{"language": "Inglese", "fluency": "B1"}]}


@pytest.fixture()
def pid(client: TestClient, normal_user_token_headers: dict[str, str], db: Session, tmp_path, monkeypatch) -> str:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    pid = client.post(f"{API}/profiles/", json={"name": f"Versioni {uuid.uuid4().hex[:12]}"},
                      headers=normal_user_token_headers).json()["id"]
    profile = db.get(Profile, uuid.UUID(pid))
    profile.sheet = SHEET  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    return pid


def test_txt_follows_the_draft_and_the_settings(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    url = f"{API}/profiles/{pid}/cv/txt"
    r = client.post(url, headers=normal_user_token_headers, json={})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert "Marco Bianchi" in r.text and "Inglese (B1)" in r.text and "<" not in r.text
    extra = {"extra": {"projects": [{"title": "Riordino", "text": "scaffali"}]}}
    r = client.post(url, headers=normal_user_token_headers, json={"settings": extra})
    assert "PROGETTI" in r.text and "Riordino: scaffali" in r.text
    draft = {**SHEET, "basics": {"name": "Anna Verdi"}}
    assert "Anna Verdi" in client.post(url, headers=normal_user_token_headers, json={"sheet": draft}).text


def test_txt_of_an_empty_profile(client: TestClient, normal_user_token_headers, db: Session, pid) -> None:  # type: ignore[no-untyped-def]
    profile = db.get(Profile, uuid.UUID(pid))
    profile.sheet = {}  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    r = client.post(f"{API}/profiles/{pid}/cv/txt", headers=normal_user_token_headers, json={})
    assert r.status_code == 200 and "None" not in r.text


def test_stampa_is_a_valid_preview_style(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    r = client.post(f"{API}/profiles/{pid}/cv/preview", headers=normal_user_token_headers, json={"style": "stampa"})
    assert r.status_code == 200 and "Marco Bianchi" in r.text


def _make(client: TestClient, headers: dict[str, str], pid: str) -> dict:
    r = client.post(f"{API}/profiles/{pid}/cv", headers=headers, json={"style": "ats", "lang": "it"})
    assert r.status_code == 200, r.text
    return r.json()


def test_duplicate_makes_a_new_version_with_its_own_files(client: TestClient, normal_user_token_headers, db: Session, pid) -> None:  # type: ignore[no-untyped-def]
    first = _make(client, normal_user_token_headers, pid)
    r = client.post(f"{API}/profiles/{pid}/cv/{first['id']}/duplicate", headers=normal_user_token_headers)
    assert r.status_code == 200, r.text
    copy = r.json()
    assert copy["id"] != first["id"] and copy["version"] == first["version"] + 1
    assert copy["pdf_document_id"] not in (None, first["pdf_document_id"])
    assert copy["docx_document_id"] not in (None, first["docx_document_id"])
    assert db.get(Document, uuid.UUID(copy["pdf_document_id"])) is not None


def test_delete_removes_the_version_and_its_files_only(client: TestClient, normal_user_token_headers, db: Session, pid) -> None:  # type: ignore[no-untyped-def]
    a, b = _make(client, normal_user_token_headers, pid), _make(client, normal_user_token_headers, pid)
    r = client.delete(f"{API}/profiles/{pid}/cv/{a['id']}", headers=normal_user_token_headers)
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.get(GeneratedCV, uuid.UUID(a["id"])) is None and db.get(Document, uuid.UUID(a["pdf_document_id"])) is None
    assert db.get(GeneratedCV, uuid.UUID(b["id"])) is not None and db.get(Document, uuid.UUID(b["pdf_document_id"])) is not None


def test_version_of_another_profile_is_not_found(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    other = client.post(f"{API}/profiles/", json={"name": f"Altro {uuid.uuid4().hex[:12]}"},
                        headers=normal_user_token_headers).json()["id"]
    cv = _make(client, normal_user_token_headers, pid)
    assert client.post(f"{API}/profiles/{other}/cv/{cv['id']}/duplicate", headers=normal_user_token_headers).status_code == 404
    assert client.delete(f"{API}/profiles/{other}/cv/{cv['id']}", headers=normal_user_token_headers).status_code == 404
    assert client.delete(f"{API}/profiles/{pid}/cv/{uuid.uuid4()}", headers=normal_user_token_headers).status_code == 404


def test_ats_check_in_one_click_reads_the_draft_pdf(client: TestClient, normal_user_token_headers, pid) -> None:  # type: ignore[no-untyped-def]
    r = client.post(f"{API}/profiles/{pid}/cv/ats-check", headers=normal_user_token_headers, json={})
    assert r.status_code == 200, r.text
    body = r.json()
    assert 0 <= body["score"] <= 100 and body["checks"] and all({"text", "ok"} <= set(c) for c in body["checks"])


def test_ats_check_of_an_empty_profile_does_not_break(client: TestClient, normal_user_token_headers, db: Session, pid) -> None:  # type: ignore[no-untyped-def]
    profile = db.get(Profile, uuid.UUID(pid))
    profile.sheet = {}  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    r = client.post(f"{API}/profiles/{pid}/cv/ats-check", headers=normal_user_token_headers, json={})
    assert r.status_code == 200 and "score" in r.json()


def test_delete_stops_before_touching_anything_if_one_file_is_in_use(client: TestClient, normal_user_token_headers, db: Session, pid) -> None:  # type: ignore[no-untyped-def]
    from searchjob.companies.models import Company, Outreach
    cv = _make(client, normal_user_token_headers, pid)
    company = Company(profile_id=uuid.UUID(pid), name="Magazzini Finti")
    db.add(company)
    db.commit()
    db.add(Outreach(company_id=company.id, profile_id=uuid.UUID(pid), cv_document_id=uuid.UUID(cv["docx_document_id"]),
                    status="queued"))
    db.commit()
    r = client.delete(f"{API}/profiles/{pid}/cv/{cv['id']}", headers=normal_user_token_headers)
    assert r.status_code == 409
    db.expire_all()  # il PDF libero viene prima del DOCX in uso: non deve sparire da solo
    assert db.get(GeneratedCV, uuid.UUID(cv["id"])) is not None
    assert db.get(Document, uuid.UUID(cv["pdf_document_id"])) is not None
    assert db.get(Document, uuid.UUID(cv["docx_document_id"])) is not None
