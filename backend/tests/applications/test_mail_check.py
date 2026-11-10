"""Verifica dell'email (Gmail che «non funziona»): invio e lettura, password pulita, messaggi chiari, mai la password."""

import smtplib

import pytest
from imap_tools.errors import MailboxLoginError

from searchjob.applications import mail_check, mailer
from searchjob.applications.models import MailAccount
from searchjob.mail import imap

GMAIL = MailAccount(address="mario.finto@gmail.com", smtp_host="smtp.gmail.com", smtp_port=587, security="starttls",
                    imap_host="imap.gmail.com", imap_port=993)
APP_PASSWORD = "abcd efgh ijkl mnop"


class _Smtp:
    def __init__(self, error: Exception | None = None) -> None:
        self.error, self.logins = error, []

    def __enter__(self) -> _Smtp:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def login(self, user: str, password: str) -> None:
        self.logins.append(password)
        if self.error:
            raise self.error


@pytest.fixture
def servers(monkeypatch: pytest.MonkeyPatch) -> dict:
    state: dict = {"smtp": _Smtp(), "imap_error": None, "imap_logins": []}
    monkeypatch.setattr(mailer, "_connect", lambda account, timeout: state["smtp"])

    def imap_login(account: MailAccount, password: str) -> None:
        state["imap_logins"].append(password)
        if state["imap_error"]:
            raise state["imap_error"]

    monkeypatch.setattr(imap, "check_login", imap_login)
    return state


def test_app_password_spaces_are_removed_for_gmail(servers: dict) -> None:
    out = mail_check.check_account(GMAIL, APP_PASSWORD)
    assert out.ok and out.smtp_ok and out.imap_ok
    assert servers["smtp"].logins == ["abcdefghijklmnop"] and servers["imap_logins"] == ["abcdefghijklmnop"]
    assert mail_check.clean_password("  Pass Con Spazi \n", "smtp.libero.it") == "Pass Con Spazi"  # altri: solo i bordi


def test_normal_gmail_password_explains_app_password(servers: dict) -> None:
    servers["smtp"] = _Smtp(smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted"))
    out = mail_check.check_account(GMAIL, "PasswordNormale1")
    assert not out.ok and not out.smtp_ok
    assert "password per le app" in out.message and "verifica in due passaggi" in out.message
    assert "PasswordNormale1" not in out.message and "535" not in out.message


def test_imap_disabled_is_reported_even_if_sending_works(servers: dict) -> None:
    servers["imap_error"] = MailboxLoginError(("NO", [b"[ALERT] IMAP access is disabled for your account"]), "OK")
    out = mail_check.check_account(GMAIL, APP_PASSWORD)
    assert not out.ok and out.smtp_ok and not out.imap_ok
    assert "Attiva IMAP" in out.message and "Inoltro e POP/IMAP" in out.message


def test_imap_wrong_password_and_network_errors(servers: dict) -> None:
    servers["imap_error"] = MailboxLoginError(("NO", [b"[AUTHENTICATIONFAILED] Invalid credentials"]), "OK")
    assert "password per le app" in mail_check.check_account(GMAIL, APP_PASSWORD).message
    servers["imap_error"] = None
    servers["smtp"] = _Smtp(TimeoutError("timed out"))
    out = mail_check.check_account(GMAIL, APP_PASSWORD)
    assert "Connessione non riuscita" in out.message and not out.smtp_ok


def test_other_provider_generic_message(servers: dict) -> None:
    libero = MailAccount(address="x@libero.it", smtp_host="smtp.libero.it", smtp_port=465, security="ssl")
    servers["smtp"] = _Smtp(smtplib.SMTPAuthenticationError(535, b"authentication failed"))
    out = mail_check.check_account(libero, "segreta")
    assert "libero.it" in out.message and "segreta" not in out.message


def test_verify_routes_use_full_check(client, superuser_token_headers, servers, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from searchjob.core.config import settings
    from searchjob.core.vault import vault

    vault.reset()
    vault.setup("password-test")
    api, h = settings.API_V1_STR, superuser_token_headers
    servers["imap_error"] = MailboxLoginError(("NO", [b"[ALERT] IMAP access is disabled"]), "OK")
    body = client.post(f"{api}/catalog/connettori/gmail/verify",
                       json={"values": {"indirizzo": "mario.finto@gmail.com", "password": APP_PASSWORD}}, headers=h).json()
    assert body["ok"] is False and "Attiva IMAP" in body["message"]
    saved = client.put(f"{api}/settings/mail", json={"address": "mario.finto@gmail.com", "smtp_host": "smtp.gmail.com",
                                                     "password": APP_PASSWORD, "imap_host": "imap.gmail.com"}, headers=h)
    assert saved.status_code == 200
    assert vault.get_secret("smtp:mario.finto@gmail.com") == "abcdefghijklmnop"  # salvata senza spazi
    servers["imap_error"] = None
    again = client.post(f"{api}/settings/mail/mario.finto@gmail.com/verify", headers=h).json()
    assert again["ok"] and again["imap_ok"]
    vault.reset()
