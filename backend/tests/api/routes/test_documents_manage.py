"""Anteprima, dati collegati ed eliminazione di un documento dall'API (spec Fase 9 §1)."""

import uuid

from fastapi.testclient import TestClient

from searchjob.core import files
from searchjob.core.config import settings
from searchjob.core.vault import vault
from tests.utils.docs import make_docx, make_pdf

API = settings.API_V1_STR


def _setup(client: TestClient, h: dict[str, str], tmp_path, monkeypatch) -> str:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    return client.post(f"{API}/profiles/", json={"name": f"Vedi {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]


def test_view_text_data_and_delete(client: TestClient, normal_user_token_headers: dict[str, str],  # type: ignore[no-untyped-def]
                                   tmp_path, monkeypatch) -> None:
    h = normal_user_token_headers
    pid = _setup(client, h, tmp_path, monkeypatch)
    pdf, docx = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[
        ("files", ("cv.pdf", make_pdf(["Ciao"]), "application/pdf")),
        ("files", ("lettera.docx", make_docx(["Magazziniere esperto"]), "application/octet-stream"))]).json()
    assert pdf["phase"] == "caricato" and pdf["progress"] == 5
    view = client.get(f"{API}/documents/{pdf['id']}/view", headers=h)
    assert view.status_code == 200 and view.content.startswith(b"%PDF")
    assert view.headers["content-disposition"].startswith("inline")
    assert "Magazziniere esperto" in client.get(f"{API}/documents/{docx['id']}/text", headers=h).json()["text"]
    assert client.get(f"{API}/documents/{pdf['id']}/data", headers=h).json() == []
    assert client.delete(f"{API}/documents/{pdf['id']}?keep_data=false", headers=h).status_code == 200
    assert client.get(f"{API}/documents/{pdf['id']}/view", headers=h).status_code == 404
    names = [d["original_name"] for d in client.get(f"{API}/profiles/{pid}/documents", headers=h).json()]
    assert names == ["lettera.docx"]


def test_view_with_locked_vault_asks_to_unlock(client: TestClient, normal_user_token_headers: dict[str, str],  # type: ignore[no-untyped-def]
                                               tmp_path, monkeypatch) -> None:
    h = normal_user_token_headers
    pid = _setup(client, h, tmp_path, monkeypatch)
    doc = client.post(f"{API}/profiles/{pid}/documents", headers=h,
                      files=[("files", ("cv.pdf", make_pdf(["x"]), "application/pdf"))]).json()[0]
    vault.lock()
    r = client.get(f"{API}/documents/{doc['id']}/view", headers=h)
    assert r.status_code == 409 and "Sblocca" in r.json()["detail"]


def test_reading_words_fields_page_image(client: TestClient, normal_user_token_headers: dict[str, str],  # type: ignore[no-untyped-def]
                                         db, tmp_path, monkeypatch) -> None:
    """F36: parole con posizioni e dati letti sulla pagina; pagina come immagine; solo del proprietario."""
    from searchjob.profiles.models import Profile

    h = normal_user_token_headers
    pid = _setup(client, h, tmp_path, monkeypatch)
    doc = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[
        ("files", ("att.pdf", make_pdf(["Attestato antincendio", "della durata di 4 ore", "concluso il 15/03/2022"]),
                   "application/pdf"))]).json()[0]
    profile = db.get(Profile, uuid.UUID(pid))
    profile.sheet = {"attestati": [{"nome": "Attestato antincendio", "durata": "4 ore", "data": "2022-03-15",
                                    "numero": "NON-NEL-FILE", "source": {"document_id": doc["id"]}}]}
    db.add(profile)
    db.commit()
    r = client.get(f"{API}/documents/{doc['id']}/reading?page=0", headers=h)
    assert r.status_code == 200
    body = r.json()
    assert body["pages"] == 1 and body["method"] == "testo" and body["words"][0]["t"] == "Attestato"
    labels = {f["label"]: f["words"] for f in body["fields"]}
    assert set(labels) == {"Corso", "Durata", "Data"}  # «Numero» non c'è nel file: non si illumina
    assert [body["words"][i]["t"] for i in labels["Durata"]] == ["4", "ore"]
    assert [body["words"][i]["t"] for i in labels["Data"]] == ["15/03/2022"]  # data della scheda in formato ISO
    img = client.get(f"{API}/documents/{doc['id']}/page-image?page=0", headers=h)
    assert img.status_code == 200 and img.content[:2] == b"\xff\xd8" and img.headers["cache-control"] == "no-store"
    assert client.get(f"{API}/documents/{doc['id']}/reading?page=5", headers=h).status_code == 404
    vault.lock()
    assert client.get(f"{API}/documents/{doc['id']}/reading?page=0", headers=h).status_code == 409


def test_reading_not_available_for_text_formats(client: TestClient, normal_user_token_headers: dict[str, str],  # type: ignore[no-untyped-def]
                                                tmp_path, monkeypatch) -> None:
    h = normal_user_token_headers
    pid = _setup(client, h, tmp_path, monkeypatch)
    doc = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[
        ("files", ("lettera.docx", make_docx(["Ciao"]), "application/octet-stream"))]).json()[0]
    assert client.get(f"{API}/documents/{doc['id']}/reading?page=0", headers=h).status_code == 415
    assert client.get(f"{API}/documents/{uuid.uuid4()}/reading?page=0", headers=h).status_code == 404
