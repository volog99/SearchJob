"""«Termini accettati»: l'audit non conserva l'indirizzo email dell'utente (errore R9b-11)."""

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.core.audit import Audit
from searchjob.core.config import settings
from tests.catalog.test_connector_setup import API, _clean, _profile  # noqa: F401  (fixture condivisa)


def test_terms_audit_has_no_email(client: TestClient, db: Session, normal_user_token_headers: dict[str, str]) -> None:
    profile = _profile(db, settings.EMAIL_TEST_USER)
    body = {"profile_id": str(profile.id), "accept_terms": True}
    assert client.post(f"{API}/jobspy/save", json=body, headers=normal_user_token_headers).status_code == 200
    entry = db.exec(select(Audit).where(Audit.what == "termini_accettati")).first()
    assert entry is not None
    assert "@" not in entry.who and entry.who
