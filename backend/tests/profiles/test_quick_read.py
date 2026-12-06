"""Primo avvio (C8): il CV si legge sul PC senza AI; contatti, nome e patenti dal testo, mai inventati."""

import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core import files
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.documents.models import Document
from searchjob.profiles import quick_read
from tests.utils.docs import make_pdf

API = settings.API_V1_STR
CV = """Marco Bianchi
Magazziniere carrellista
Via Finta 1, Bergamo
Cell. 333 000 0000 - marco.bianchi@posta.esempio
Patente B, C con CQC
Esperienze: Magazziniere presso Logistica Nord, 2021 - oggi"""


def test_legge_nome_contatti_e_patenti() -> None:
    found = quick_read.read_text(CV)
    assert found.name == "Marco Bianchi"
    assert found.email == "marco.bianchi@posta.esempio"
    assert found.phone == "333 000 0000"
    assert found.patenti == ["B", "C"]


def test_testo_vuoto_o_senza_dati_non_inventa_nulla() -> None:
    empty = quick_read.read_text("")
    assert (empty.name, empty.email, empty.phone, empty.patenti) == (None, None, None, [])
    # falsi positivi: un titolo non è un nome, una data o un anno non sono un telefono, «patente» da sola niente
    other = quick_read.read_text("Curriculum Vitae\nEsperienza dal 2019 al 2021, matricola 12345678\nla patente")
    assert (other.name, other.phone, other.patenti) == (None, None, [])


def test_piu_documenti_il_primo_valore_vince() -> None:
    merged = quick_read.read_texts(["Anna Verdi\nanna@posta.esempio", "Marco Bianchi\n333 111 2222"])
    assert (merged.name, merged.email, merged.phone) == ("Anna Verdi", "anna@posta.esempio", "333 111 2222")


def _profile(client: TestClient, h: dict[str, str], tmp_path, monkeypatch) -> str:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    return client.post(f"{API}/profiles/", json={"name": f"QR {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]


def test_rotta_profilo_vuoto_e_con_cv(client: TestClient, normal_user_token_headers: dict[str, str],  # type: ignore[no-untyped-def]
                                      db: Session, tmp_path, monkeypatch) -> None:
    h = normal_user_token_headers
    pid = _profile(client, h, tmp_path, monkeypatch)
    empty = client.get(f"{API}/profiles/{pid}/quick-read", headers=h).json()
    assert empty == {"documents": 0, "reading": 0, "name": None, "email": None, "phone": None, "patenti": []}
    doc = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[
        ("files", ("cv.pdf", make_pdf(CV.splitlines()), "application/pdf"))]).json()[0]
    row = db.get(Document, uuid.UUID(doc["id"]))
    assert row is not None
    row.text, row.status = None, "caricato"  # ancora in lettura
    db.add(row)
    db.commit()
    waiting = client.get(f"{API}/profiles/{pid}/quick-read", headers=h).json()
    assert waiting["documents"] == 0 and waiting["reading"] == 1 and waiting["email"] is None
    row.text, row.status = CV, "testo_estratto"
    db.add(row)
    db.commit()
    done = client.get(f"{API}/profiles/{pid}/quick-read", headers=h).json()
    assert done["reading"] == 0 and done["name"] == "Marco Bianchi" and done["patenti"] == ["B", "C"]


def test_i_documenti_d_identita_non_entrano(client: TestClient, normal_user_token_headers: dict[str, str],  # type: ignore[no-untyped-def]
                                            db: Session, tmp_path, monkeypatch) -> None:
    h = normal_user_token_headers
    pid = _profile(client, h, tmp_path, monkeypatch)
    doc = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[
        ("files", ("ci.pdf", make_pdf(["x"]), "application/pdf"))]).json()[0]
    row = db.get(Document, uuid.UUID(doc["id"]))
    assert row is not None
    row.text, row.status, row.category = "REPUBBLICA ITALIANA\nCARTA D'IDENTITA'\nMario Rossi\n333 999 8888", "analizzato", "identita"
    db.add(row)
    db.commit()
    got = client.get(f"{API}/profiles/{pid}/quick-read", headers=h).json()
    assert got["name"] is None and got["phone"] is None and got["documents"] == 0
