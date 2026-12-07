"""«Scollega» la posta: l'account e la sua password escono, gli altri utenti non si toccano."""

from collections.abc import Iterator
from typing import Any

import pytest
from sqlmodel import Session

from searchjob.applications.models import MailAccount
from searchjob.core.config import settings
from searchjob.core.vault import vault

API = settings.API_V1_STR
BODY = {"address": "candidature.finte@example.com", "smtp_host": "smtp.example.com", "password": "app-finta"}


@pytest.fixture(autouse=True)
def _vault() -> Iterator[None]:
    vault.reset()
    vault.setup("password-test")
    yield
    vault.reset()


def test_delete_removes_account_and_password(client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    client.put(f"{API}/settings/mail", headers=h, json=BODY)
    assert vault.has_secret("smtp:candidature.finte@example.com")
    out = client.delete(f"{API}/settings/mail/candidature.finte@example.com", headers=h)
    assert out.status_code == 200
    left = [a["address"] for a in client.get(f"{API}/settings/mail", headers=h).json()]
    assert BODY["address"] not in left
    assert not vault.has_secret("smtp:candidature.finte@example.com")
    db.expire_all()
    assert db.get(MailAccount, "candidature.finte@example.com") is None


def test_delete_unknown_account_is_404_in_italian(client: Any, superuser_token_headers: dict[str, str]) -> None:
    out = client.delete(f"{API}/settings/mail/nessuno@example.com", headers=superuser_token_headers)
    assert out.status_code == 404 and "non trovato" in out.json()["detail"]


def test_delete_of_another_users_account_is_refused(client: Any, superuser_token_headers: dict[str, str],
                                                     normal_user_token_headers: dict[str, str]) -> None:
    client.put(f"{API}/settings/mail", headers=superuser_token_headers, json=BODY)
    out = client.delete(f"{API}/settings/mail/{BODY['address']}", headers=normal_user_token_headers)
    assert out.status_code == 404
    kept = [a["address"] for a in client.get(f"{API}/settings/mail", headers=superuser_token_headers).json()]
    assert BODY["address"] in kept
