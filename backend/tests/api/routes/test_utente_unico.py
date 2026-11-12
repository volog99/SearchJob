"""Avvio senza password (spec 2026-11-12): utente unico con token automatico; pagine degli account nascoste."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core.config import settings
from searchjob.settings.service import get_settings

API = settings.API_V1_STR


@pytest.fixture
def single_user(db: Session) -> Iterator[None]:
    s = get_settings(db)
    s.multi_user = False
    db.add(s)
    db.commit()
    yield
    s.multi_user = True  # la suite gira in modalità classica (conftest)
    db.add(s)
    db.commit()


def test_auto_login_gives_the_single_user_a_token(client: TestClient, single_user: None) -> None:
    r = client.post(f"{API}/login/auto")
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get(f"{API}/users/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["email"] == settings.FIRST_SUPERUSER


def test_auto_login_off_in_multi_user_mode(client: TestClient) -> None:
    assert client.post(f"{API}/login/auto").status_code == 404


def test_requests_without_token_are_still_refused(client: TestClient, single_user: None) -> None:
    assert client.get(f"{API}/users/me").status_code == 401  # l'API resta protetta: il token arriva da /login/auto


@pytest.mark.parametrize(("method", "path"), [
    ("post", "/password-recovery/x@finto.it"), ("post", "/reset-password/"), ("post", "/users/signup"),
    ("get", "/users/"), ("patch", "/users/me/password"), ("delete", "/users/me"),
])
def test_account_routes_hidden_in_single_user_mode(client: TestClient, single_user: None, method: str,
                                                  path: str, superuser_token_headers: dict[str, str]) -> None:
    extra = {"json": {}} if method in ("post", "patch") else {}
    r = getattr(client, method)(f"{API}{path}", headers=superuser_token_headers, **extra)
    assert r.status_code == 404


def test_signup_reported_closed_in_single_user_mode(client: TestClient, single_user: None) -> None:
    assert client.get(f"{API}/users/signup-open").json()["open"] is False
