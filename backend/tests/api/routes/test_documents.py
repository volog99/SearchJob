import uuid
from datetime import date

from fastapi.testclient import TestClient

from searchjob.core import clock, files
from searchjob.core.config import settings
from searchjob.core.vault import vault
from tests.utils.docs import make_pdf

API = settings.API_V1_STR


def test_upload_and_list(client: TestClient, normal_user_token_headers: dict[str, str], tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Up {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    r = client.post(f"{API}/profiles/{pid}/documents", headers=h,
                    files=[("files", ("cv.pdf", make_pdf(["Ciao"]), "application/pdf")),
                           ("files", ("altro.pdf", make_pdf(["Due"]), "application/pdf"))])
    assert r.status_code == 200 and len(r.json()) == 2
    listed = client.get(f"{API}/profiles/{pid}/documents", headers=h).json()
    assert {d["original_name"] for d in listed} == {"cv.pdf", "altro.pdf"}
    assert all("text" not in d for d in listed)


def test_upload_requires_unlocked_vault(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Locked {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    vault.lock()
    r = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[("files", ("cv.pdf", b"%PDF", "application/pdf"))])
    assert r.status_code == 409


def test_proposal_endpoints_ownership(client: TestClient, normal_user_token_headers: dict[str, str], db) -> None:  # type: ignore[no-untyped-def]
    from searchjob.profiles.proposals import Proposal

    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Prop {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    import uuid as _uuid

    prop = Proposal(profile_id=_uuid.UUID(pid), patch={"op": "add", "path": "skills", "value": {"name": "WMS"},
                                                       "source": {"manual": False}})
    db.add(prop)
    db.commit()
    listed = client.get(f"{API}/profiles/{pid}/proposals", headers=h).json()
    assert [p["id"] for p in listed] == [str(prop.id)]
    r = client.post(f"{API}/proposals/{prop.id}/accept", headers=h)
    assert r.status_code == 200 and r.json()["sheet"]["skills"][0]["name"] == "WMS"
    assert client.post(f"{API}/proposals/{prop.id}/accept", headers=h).status_code == 409


def test_archive_download_and_pair(client: TestClient, normal_user_token_headers: dict[str, str], tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from tests.utils.docs import make_png

    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Arch {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    a, b = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[
        ("files", ("fronte.png", make_png(), "image/png")),
        ("files", ("retro.pdf", make_pdf(["retro"]), "application/pdf"))]).json()
    dl = client.get(f"{API}/documents/{b['id']}/download", headers=h)
    assert dl.status_code == 200 and dl.content.startswith(b"%PDF")
    paired = client.post(f"{API}/documents/{a['id']}/pair", json={"other_id": b["id"]}, headers=h).json()
    assert {d["side"] for d in paired} == {"fronte", "retro"}
    merged = client.get(f"{API}/documents/group/{paired[0]['group_id']}/pdf", headers=h)
    assert merged.status_code == 200 and merged.content.startswith(b"%PDF")
    groups = client.get(f"{API}/profiles/{pid}/archive", headers=h).json()
    assert groups[0]["category"] == "identita" and all(w == [] for w in groups[0]["warnings"].values())
    assert client.get(f"{API}/profiles/{pid}/archive?q=retro", headers=h).json()[0]["documents"][0]["original_name"] == "retro.pdf"


def test_archive_expiry_uses_rome_day(client: TestClient, normal_user_token_headers: dict[str, str], db, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """SB3: «Scaduto» e «Scade presto» contano dal giorno a Roma, non da quello del PC."""
    from searchjob.documents.models import Document

    monkeypatch.setattr(clock, "today_rome", lambda now=None: date(2026, 1, 16))
    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Scad {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    docs = [Document(profile_id=uuid.UUID(pid), sha256=f"{n:064d}", original_name=f"{name}.pdf", storage_path=f"finto/{n}",
                     category="lavoro", expiry=expiry)
            for n, (name, expiry) in enumerate([("ieri", date(2026, 1, 15)), ("oggi", date(2026, 1, 16))])]
    db.add_all(docs)
    db.commit()
    group = client.get(f"{API}/profiles/{pid}/archive", headers=h).json()[0]
    assert group["warnings"] == {str(docs[0].id): ["Scaduto"], str(docs[1].id): ["Scade presto"]}
