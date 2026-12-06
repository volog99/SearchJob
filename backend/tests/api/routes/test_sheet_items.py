"""Scheda a mano via API (spec 2026-11-10 §1): voci degli elenchi, dati personali, nome della procedura guidata."""

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.ai import runner
from searchjob.core import files
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.documents.ingest import MANUAL_MESSAGE
from searchjob.documents.manage import delete_document
from searchjob.documents.models import Document
from searchjob.profiles.models import Profile
from tests.api.routes.test_profiles import _user_headers
from tests.fakes.fake_provider import FakeProvider
from tests.profiles.test_manual import ITEMS

API = settings.API_V1_STR
CHANGED = "La scheda è cambiata nel frattempo (per esempio per un documento appena letto). Riapri la voce e riprova."


@pytest.fixture()
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeProvider:
    provider = FakeProvider([])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: provider)
    return provider


def _new(client: TestClient, h: dict[str, str], **extra: Any) -> dict[str, Any]:
    # mai una parola comune come primo nome: diventa un nome noto e la si maschera nei testi di altri test
    r = client.post(f"{API}/profiles/", headers=h, json={"name": f"ProvaScheda {uuid.uuid4().hex[:12]}", **extra})
    assert r.status_code == 200
    return r.json()  # type: ignore[no-any-return]


@pytest.mark.parametrize("section", list(ITEMS))
def test_items_add_edit_remove(client: TestClient, normal_user_token_headers: dict[str, str], fake: FakeProvider,
                               section: str) -> None:
    h, pid = normal_user_token_headers, _new(client, normal_user_token_headers)["id"]
    url = f"{API}/profiles/{pid}/sheet/{section}/items"
    sheet = client.post(url, headers=h, json={"value": {**ITEMS[section], "source": {"document_id": None}}}).json()
    item = sheet[section][0]
    assert item["source"] == {"manual": True}
    before = {k: v for k, v in item.items() if k != "source"}
    edited = {**before, "cqc": False} if section == "patenti" else {**before, **{
        next(k for k, v in before.items() if isinstance(v, str)): "Nuovo"}}
    r = client.put(f"{url}/0", headers=h, json={"before": before, "value": edited})
    assert r.status_code == 200 and r.json()[section][0]["source"]["manual"] is True
    assert client.put(f"{url}/0", headers=h, json={"before": before, "value": edited}).status_code == 409
    before = {k: v for k, v in r.json()[section][0].items() if k != "source"}
    first = client.post(f"{url}/0/remove", headers=h, json={"before": before})
    assert first.status_code == 200 and first.json().get(section, []) == []
    second = client.post(f"{url}/0/remove", headers=h, json={"before": before})
    assert second.status_code == 409 and second.json()["detail"] == CHANGED
    assert fake.calls == []


def test_errors(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    h, pid = normal_user_token_headers, _new(client, normal_user_token_headers)["id"]
    base = f"{API}/profiles/{pid}/sheet"
    assert client.post(f"{base}/work/items", headers=h, json={"value": {"name": "  "}}).json()["detail"] == \
        "Scrivi almeno un campo"
    assert client.post(f"{base}/work/items", headers=h, json={"value": {"name": "x" * 201}}).status_code == 422
    unknown = client.post(f"{base}/segreti/items", headers=h, json={"value": {"name": "A"}})
    assert unknown.status_code == 404 and unknown.json()["detail"] == "Sezione della scheda sconosciuta"
    out = client.put(f"{base}/work/items/3", headers=h, json={"before": {}, "value": {"name": "A"}})
    assert out.status_code == 409 and out.json()["detail"] == CHANGED
    assert client.post(f"{base}/work/items", headers=h, json={"value": {"name": "A"}, "extra": 1}).status_code == 200


def test_other_user_gets_404(client: TestClient, normal_user_token_headers: dict[str, str], db: Session) -> None:
    pid = _new(client, normal_user_token_headers)["id"]
    other = _user_headers(client, db)
    base = f"{API}/profiles/{pid}/sheet"
    assert client.post(f"{base}/work/items", headers=other, json={"value": {"name": "A"}}).status_code == 404
    assert client.put(f"{base}/work/items/0", headers=other, json={"before": {}, "value": {}}).status_code == 404
    assert client.post(f"{base}/work/items/0/remove", headers=other, json={"before": {}}).status_code == 404
    assert client.put(f"{base}/basics", headers=other, json={"name": "X"}).status_code == 404


def test_basics_and_availability(client: TestClient, normal_user_token_headers: dict[str, str],
                                 fake: FakeProvider) -> None:
    h, pid = normal_user_token_headers, _new(client, normal_user_token_headers)["id"]
    r = client.put(f"{API}/profiles/{pid}/sheet/basics", headers=h,
                   json={"phone": " 333 ", "email": "", "location": {"city": "Bergamo"}, "manual_fields": ["email"]})
    basics = r.json()["sheet"]["basics"]
    assert basics["phone"] == "333" and "email" not in basics
    assert basics["manual_fields"] == ["location.city", "phone"]
    bad = client.put(f"{API}/profiles/{pid}/sheet/basics", headers=h, json={"email": "mario@"})
    assert bad.status_code == 422 and bad.json()["detail"] == "Controlla l'email (esempio: nome@dominio.it)"
    r = client.put(f"{API}/profiles/{pid}/sheet/disponibilita", headers=h, json=" subito, turni ")
    assert r.json()["sheet"]["disponibilita"] == "subito, turni"
    r = client.put(f"{API}/profiles/{pid}/sheet/disponibilita", headers=h, json="")
    assert r.status_code == 200 and "disponibilita" not in r.json()["sheet"]
    assert fake.calls == []


@pytest.mark.parametrize("full_name", [None, "", "   "])
def test_full_name_empty_changes_nothing(client: TestClient, normal_user_token_headers: dict[str, str],
                                         full_name: str | None) -> None:
    assert _new(client, normal_user_token_headers, full_name=full_name)["sheet"] == {}


def test_full_name_goes_to_sheet_and_completeness(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    profile = _new(client, h, full_name=" Mario Finto ")
    assert profile["sheet"]["basics"] == {"name": "Mario Finto", "manual_fields": ["name"]}
    out = client.get(f"{API}/profiles/{profile['id']}/completeness?purpose=cv", headers=h).json()
    assert "name" not in [m["key"] for m in out["missing"]]
    links = {m["key"]: m["link"] for m in out["missing"]}
    assert links["work"] == "/profilo?modifica=work" and links["skills"] == "/profilo?modifica=skills"


def test_edited_document_item_survives_document_deletion(client: TestClient, normal_user_token_headers: dict[str, str],
                                                         db: Session, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    h, pid = normal_user_token_headers, _new(client, normal_user_token_headers)["id"]
    doc = Document(profile_id=uuid.UUID(pid), original_name="cv.pdf", storage_path="x.bin", sha256=uuid.uuid4().hex, mime="application/pdf",
                   status="analizzato")
    db.add(doc)
    profile = db.get(Profile, uuid.UUID(pid))
    profile.sheet = {"work": [{"name": "Alfa", "source": {"document_id": str(doc.id)}},  # type: ignore[union-attr]
                              {"name": "Beta", "source": {"document_id": str(doc.id)}}]}
    db.add(profile)
    db.commit()
    url = f"{API}/profiles/{pid}/sheet/work/items/0"
    before = client.get(f"{API}/profiles/{pid}", headers=h).json()["sheet"]["work"][0]
    before.pop("source")
    assert client.put(url, headers=h, json={"before": before, "value": {**before, "position": "Magazziniere"}}).status_code == 200
    db.refresh(doc)
    delete_document(db, doc, keep_data=False)
    db.expire_all()
    work = db.get(Profile, uuid.UUID(pid)).sheet["work"]  # type: ignore[union-attr]
    assert [w["name"] for w in work] == ["Alfa"] and work[0]["source"]["manual"] is True


def test_needs_manual_only_for_unreadable_documents(client: TestClient, normal_user_token_headers: dict[str, str],
                                                   db: Session) -> None:
    h, pid = normal_user_token_headers, _new(client, normal_user_token_headers)["id"]
    for message in (MANUAL_MESSAGE, "Altro problema", None):
        db.add(Document(profile_id=uuid.UUID(pid), original_name=f"{message}.pdf", storage_path="x.bin", sha256=uuid.uuid4().hex,
                        mime="application/pdf", status="da_verificare",
                        status_message=message))
    db.commit()
    docs = client.get(f"{API}/profiles/{pid}/documents", headers=h).json()
    assert sorted(d["needs_manual"] for d in docs) == [False, False, True]
    archive = client.get(f"{API}/profiles/{pid}/archive", headers=h).json()
    assert [d["needs_manual"] for g in archive for d in g["documents"]].count(True) == 1


def test_restore_item_route_checks_before_and_owner(client: TestClient, normal_user_token_headers: dict[str, str],
                                                    db: Session) -> None:
    h, pid = normal_user_token_headers, _new(client, normal_user_token_headers)["id"]
    base = f"{API}/profiles/{pid}/sheet/attestati/items"
    client.post(base, headers=h, json={"value": {"nome": "Antincendio", "ente": "A"}})
    original = client.get(f"{API}/profiles/{pid}", headers=h).json()["sheet"]["attestati"][0]
    sheet = client.put(f"{base}/0", headers=h, json={"before": {"nome": "Antincendio", "ente": "A"},
                                                      "value": {"nome": "Antincendio", "ente": "B"}}).json()
    assert sheet["attestati"][0]["ente"] == "B"
    stale = client.post(f"{base}/0/restore", headers=h, json={"before": {"nome": "X", "ente": "B"}, "value": original})
    assert stale.status_code == 409
    other = _user_headers(client, db)
    assert client.post(f"{base}/0/restore", headers=other,
                       json={"before": {"nome": "Antincendio", "ente": "B"}, "value": original}).status_code == 404
    ok = client.post(f"{base}/0/restore", headers=h,
                     json={"before": {"nome": "Antincendio", "ente": "B"}, "value": original})
    assert ok.status_code == 200 and ok.json()["attestati"][0] == original
