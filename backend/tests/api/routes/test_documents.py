from fastapi.testclient import TestClient

from searchjob.core import files
from searchjob.core.config import settings
from searchjob.core.vault import vault
from tests.utils.docs import make_pdf

API = settings.API_V1_STR


def test_upload_and_list(client: TestClient, normal_user_token_headers: dict[str, str], tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": "Up"}, headers=h).json()["id"]
    r = client.post(f"{API}/profiles/{pid}/documents", headers=h,
                    files=[("files", ("cv.pdf", make_pdf(["Ciao"]), "application/pdf")),
                           ("files", ("altro.pdf", make_pdf(["Due"]), "application/pdf"))])
    assert r.status_code == 200 and len(r.json()) == 2
    listed = client.get(f"{API}/profiles/{pid}/documents", headers=h).json()
    assert {d["original_name"] for d in listed} == {"cv.pdf", "altro.pdf"}
    assert all("text" not in d for d in listed)


def test_upload_requires_unlocked_vault(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": "Locked"}, headers=h).json()["id"]
    vault.lock()
    r = client.post(f"{API}/profiles/{pid}/documents", headers=h, files=[("files", ("cv.pdf", b"%PDF", "application/pdf"))])
    assert r.status_code == 409
