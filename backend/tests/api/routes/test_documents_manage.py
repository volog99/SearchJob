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


def test_reading_and_page_image_errors_are_clear_not_500(client: TestClient, normal_user_token_headers: dict[str, str],  # type: ignore[no-untyped-def]
                                                         tmp_path, monkeypatch) -> None:
    """R7b (revisione): PDF che non si apre -> 422; pagina fuori indice -> 404, anche per l'immagine."""
    h = normal_user_token_headers
    pid = _setup(client, h, tmp_path, monkeypatch)
    good = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[
        ("files", ("ok.pdf", make_pdf(["Ciao"]), "application/pdf"))]).json()[0]
    assert client.get(f"{API}/documents/{good['id']}/page-image?page=9", headers=h).status_code == 404
    assert client.get(f"{API}/documents/{good['id']}/reading?page=-1", headers=h).status_code == 404
    from sqlmodel import Session

    from searchjob.core.db import engine
    from searchjob.core.files import save_file
    from searchjob.documents.models import Document

    with Session(engine) as s:
        doc = s.get(Document, uuid.UUID(good["id"]))
        assert doc is not None
        doc.storage_path = save_file(f"rotto/{uuid.uuid4().hex}.pdf", b"%PDF-1.4 rovinato", encrypted=False)
        doc.encrypted = False
        s.add(doc)
        s.commit()
    for route in ("reading", "page-image"):
        r = client.get(f"{API}/documents/{good['id']}/{route}?page=0", headers=h)
        assert r.status_code == 422 and "non si può mostrare" in r.json()["detail"]


def test_reading_and_page_image_hidden_from_other_users(client: TestClient, db,  # type: ignore[no-untyped-def]
                                                        normal_user_token_headers: dict[str, str],
                                                        tmp_path, monkeypatch) -> None:
    """R7b: un altro utente non vede né le parole né la pagina di un documento non suo (404)."""
    from tests.api.routes.test_profiles import _user_headers

    h = normal_user_token_headers
    pid = _setup(client, h, tmp_path, monkeypatch)
    doc = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[
        ("files", ("ok.pdf", make_pdf(["Ciao"]), "application/pdf"))]).json()[0]
    other = _user_headers(client, db)
    for route in ("reading", "page-image"):
        assert client.get(f"{API}/documents/{doc['id']}/{route}?page=0", headers=other).status_code == 404
        assert client.get(f"{API}/documents/{doc['id']}/{route}?page=0", headers=h).status_code == 200


def test_reading_includes_pending_fields_with_section_and_unplaced(client: TestClient, db,  # type: ignore[no-untyped-def]
                                                                   normal_user_token_headers: dict[str, str],
                                                                   tmp_path, monkeypatch) -> None:
    """R7b (Carlo, 06/12): durante il caricamento la finestra anima anche i dati ancora da confermare, ognuno con
    la sua sezione; quelli che la pagina non riporta stanno a parte (da verificare), mai evidenziati a occhio."""
    from searchjob.profiles.proposals import Proposal

    h = normal_user_token_headers
    pid = _setup(client, h, tmp_path, monkeypatch)
    doc = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[
        ("files", ("att.pdf", make_pdf(["Attestato antincendio", "della durata di 4 ore"]), "application/pdf"))]).json()[0]
    first = client.get(f"{API}/documents/{doc['id']}/reading?page=0", headers=h).json()
    assert first["fields"] == [] and first["unplaced"] == []  # analisi non ancora finita: niente dati
    db.add(Proposal(profile_id=uuid.UUID(pid), document_id=uuid.UUID(doc["id"]), status="in_attesa", patch={
        "op": "add", "path": "attestati", "value": {"nome": "Attestato antincendio", "durata": "4 ore",
                                                    "numero": "NON-NEL-FILE"}}))
    db.add(Proposal(profile_id=uuid.UUID(pid), document_id=uuid.UUID(doc["id"]), status="rifiutata", patch={
        "op": "add", "path": "attestati", "value": {"nome": "Rifiutato"}}))
    db.commit()
    body = client.get(f"{API}/documents/{doc['id']}/reading?page=0", headers=h).json()
    found = {f["label"]: f for f in body["fields"]}
    assert set(found) == {"Corso", "Durata"} and found["Durata"]["section"] == "attestati"
    assert [(u["label"], u["value"], u["section"]) for u in body["unplaced"]] == [("Numero", "NON-NEL-FILE", "attestati")]
