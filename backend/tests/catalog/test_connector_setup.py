"""«Aggiungi connettore» dalla libreria: Verifica senza salvare, poi Salva (spec Selezione rapida §5.3)."""

import json
import smtplib
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.applications import mailer
from searchjob.applications.models import MailAccount
from searchjob.connectors import mcp_client
from searchjob.connectors.models import Connector
from searchjob.core.audit import Audit
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.jobs import websearch
from searchjob.jobs.models import Source
from searchjob.jobs.websearch import WebResult
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings

API = f"{settings.API_V1_STR}/catalog/connettori"
FAKE_KEY = "tvly-chiave-finta-123"
FAKE_PASSWORD = "password-finta-456"
FAKE_TOKEN = "token-finto-789"
MAIL = "candidature.prova@gmail.com"
INDEED_KEY = "chiave-indeed-finta-000"
FILESYSTEM_VERSION = "2.2.0"


@pytest.fixture(autouse=True)
def _clean(db: Session) -> Iterator[None]:
    vault.reset()
    vault.setup("password-test")
    yield
    db.exec(delete(MailAccount).where(MailAccount.address.in_([MAIL, "altro.prova@example.com"])))  # type: ignore[attr-defined]
    db.exec(delete(Connector).where(Connector.name.in_(["GitHub", "Cartella del PC (Filesystem)"])))  # type: ignore[attr-defined]
    db.exec(delete(Source).where(Source.kind == "jobspy"))  # type: ignore[call-overload]
    db.exec(delete(Audit).where(Audit.what == "termini_accettati"))  # type: ignore[call-overload]
    db.exec(delete(Profile).where(Profile.name == "Profilo connettori"))  # type: ignore[call-overload]
    db.commit()
    vault.reset()


class _Web:
    def __init__(self, results: list[WebResult], error: str | None = None) -> None:
        self.results, self.last_error = results, error

    def search(self, _query: str, max_results: int = 10) -> list[WebResult]:
        return self.results[:max_results]


def _profile(db: Session, email: str) -> Profile:
    owner = db.exec(select(User).where(User.email == email)).one()
    profile = Profile(owner_id=owner.id, name="Profilo connettori", sheet={})
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def test_web_search_key_verify_does_not_save_then_save(client: TestClient, monkeypatch: pytest.MonkeyPatch,
                                                       normal_user_token_headers: dict[str, str],
                                                       superuser_token_headers: dict[str, str]) -> None:
    seen: list[tuple[str, str | None]] = []

    def backend_for(name: str, key: str | None) -> _Web:
        seen.append((name, key))
        return _Web([WebResult(url="https://example.com", title="Offerte")])

    monkeypatch.setattr(websearch, "backend_for", backend_for)
    body = {"values": {"chiave": FAKE_KEY}}
    r = client.post(f"{API}/tavily/verify", json=body, headers=normal_user_token_headers)
    assert r.status_code == 200 and r.json()["ok"] is True, r.text
    assert seen == [("tavily", FAKE_KEY)] and not vault.has_secret("api:tavily")
    refused = client.post(f"{API}/tavily/save", json=body, headers=normal_user_token_headers)
    assert refused.status_code == 403 and "amministratore" in refused.json()["detail"]  # chiave globale
    assert not vault.has_secret("api:tavily")
    saved = client.post(f"{API}/tavily/save", json=body, headers=superuser_token_headers)
    assert saved.status_code == 200, saved.text
    assert FAKE_KEY not in saved.text and vault.get_secret("api:tavily") == FAKE_KEY
    catalog_page = client.get(f"{settings.API_V1_STR}/catalog/connettori", headers=normal_user_token_headers).text
    assert FAKE_KEY not in catalog_page and "api:tavily" not in catalog_page


def test_web_search_verify_failure_and_free_backend(client: TestClient, monkeypatch: pytest.MonkeyPatch,
                                                    normal_user_token_headers: dict[str, str],
                                                    superuser_token_headers: dict[str, str]) -> None:
    monkeypatch.setattr(websearch, "backend_for", lambda _n, _k: _Web([], "Tavily non risponde (HTTPError)"))
    r = client.post(f"{API}/tavily/verify", json={"values": {"chiave": "sbagliata"}}, headers=normal_user_token_headers)
    assert r.json()["ok"] is False and "Tavily non risponde" in r.json()["message"]
    monkeypatch.setattr(websearch, "backend_for", lambda _n, _k: _Web([WebResult(url="https://example.com")]))
    free = client.post(f"{API}/duckduckgo/save", json={}, headers=superuser_token_headers)
    assert free.status_code == 200 and "senza chiave" in free.json()["message"]


def test_required_fields_and_empty_optional_ones(client: TestClient, monkeypatch: pytest.MonkeyPatch,
                                                 normal_user_token_headers: dict[str, str],
                                                 superuser_token_headers: dict[str, str]) -> None:
    r = client.post(f"{API}/tavily/save", json={"values": {"chiave": "  "}}, headers=superuser_token_headers)
    assert r.status_code == 422 and "Chiave API" in r.json()["detail"]
    monkeypatch.setattr(mailer, "check_login", lambda _a, _p: None)
    values = {"indirizzo": "altro.prova@example.com", "password": FAKE_PASSWORD, "smtp_porta": "", "imap_host": ""}
    missing = client.post(f"{API}/altro/verify", json={"values": values}, headers=normal_user_token_headers)
    assert missing.status_code == 422 and "SMTP" in missing.json()["detail"]
    values["smtp_host"] = "smtp.example.com"
    ok = client.post(f"{API}/altro/save", json={"values": values}, headers=normal_user_token_headers)
    assert ok.status_code == 200, ok.text


def test_email_from_library_is_the_same_account_list(client: TestClient, monkeypatch: pytest.MonkeyPatch, db: Session,
                                                     normal_user_token_headers: dict[str, str]) -> None:
    tried: list[tuple[str, int, str]] = []
    monkeypatch.setattr(mailer, "check_login", lambda a, p: tried.append((a.smtp_host, a.smtp_port, p)))
    from searchjob.mail import imap

    monkeypatch.setattr(imap, "check_login", lambda a, p: tried.append((imap.imap_host(a), a.imap_port, p)))
    body = {"values": {"indirizzo": MAIL, "password": FAKE_PASSWORD}}
    r = client.post(f"{API}/gmail/verify", json=body, headers=normal_user_token_headers)
    assert r.json()["ok"] is True  # invio e lettura verificati, con la password senza spazi
    assert tried == [("smtp.gmail.com", 587, FAKE_PASSWORD.replace(" ", "")), ("imap.gmail.com", 993,
                                                                             FAKE_PASSWORD.replace(" ", ""))]
    assert db.get(MailAccount, MAIL) is None
    saved = client.post(f"{API}/gmail/save", json=body, headers=normal_user_token_headers)
    assert saved.status_code == 200 and FAKE_PASSWORD not in saved.text
    accounts = client.get(f"{settings.API_V1_STR}/settings/mail", headers=normal_user_token_headers).json()
    gmail = next(a for a in accounts if a["address"] == MAIL)
    assert gmail["smtp_host"] == "smtp.gmail.com" and gmail["imap_host"] == "imap.gmail.com"
    assert vault.get_secret(f"smtp:{MAIL}") == FAKE_PASSWORD.replace(" ", "")

    def refuse(_a: Any, _p: str) -> None:
        raise smtplib.SMTPAuthenticationError(535, b"credenziali non valide")

    monkeypatch.setattr(mailer, "check_login", refuse)
    bad = client.post(f"{API}/gmail/verify", json=body, headers=normal_user_token_headers).json()
    assert bad["ok"] is False and "password per le app" in bad["message"] and FAKE_PASSWORD not in json.dumps(bad, ensure_ascii=False)


def test_remote_mcp_saved_off_with_token_in_vault(client: TestClient, monkeypatch: pytest.MonkeyPatch, db: Session,
                                                  normal_user_token_headers: dict[str, str]) -> None:
    calls: list[tuple[str | None, str | None]] = []

    def list_tools(conn: Connector, token: str | None) -> list[dict[str, Any]]:
        calls.append((conn.url, token))
        return [{"name": "cerca_issue", "description": "", "input_schema": {}, "read_only": True}]

    monkeypatch.setattr(mcp_client, "list_tools", list_tools)
    body = {"values": {"token": FAKE_TOKEN}}
    r = client.post(f"{API}/github/verify", json=body, headers=normal_user_token_headers)
    assert r.json() == {"ok": True, "message": "Collegamento riuscito: 1 strumenti", "tools": ["cerca_issue"]}
    assert db.exec(select(Connector).where(Connector.name == "GitHub")).first() is None
    saved = client.post(f"{API}/github/save", json=body, headers=normal_user_token_headers)
    assert saved.status_code == 200 and FAKE_TOKEN not in saved.text
    conn = db.get(Connector, uuid.UUID(saved.json()["id"]))
    assert conn is not None and conn.enabled is False and conn.url == "https://api.githubcopilot.com/mcp/"
    assert conn.status == "ok" and vault.get_secret(f"connector:{conn.id}") == FAKE_TOKEN
    assert calls[0] == ("https://api.githubcopilot.com/mcp/", FAKE_TOKEN)


def test_local_mcp_only_for_admin(client: TestClient, monkeypatch: pytest.MonkeyPatch, db: Session,
                                  normal_user_token_headers: dict[str, str],
                                  superuser_token_headers: dict[str, str]) -> None:
    commands: list[list[str] | None] = []
    monkeypatch.setattr(mcp_client, "list_tools", lambda c, _t: commands.append(c.command) or [])
    body = {"values": {"cartella": "C:/Prove/Condivisa"}}
    for action in ("verify", "save"):
        assert client.post(f"{API}/filesystem/{action}", json=body,
                           headers=normal_user_token_headers).status_code == 403
    r = client.post(f"{API}/filesystem/save", json=body, headers=superuser_token_headers)
    assert r.status_code == 200, r.text
    assert commands[-1] == ["npx", "-y", f"@modelcontextprotocol/server-filesystem@{FILESYSTEM_VERSION}",
                            "C:/Prove/Condivisa"]  # versione fissata: niente pacchetti cambiati a sorpresa
    conn = db.get(Connector, uuid.UUID(r.json()["id"]))
    assert conn is not None and conn.transport == "stdio" and conn.enabled is False


def test_portal_against_terms_needs_confirmation_and_audit(client: TestClient, db: Session,
                                                          normal_user_token_headers: dict[str, str]) -> None:
    profile = _profile(db, settings.EMAIL_TEST_USER)
    no_profile = client.post(f"{API}/jobspy/save", json={"accept_terms": True}, headers=normal_user_token_headers)
    assert no_profile.status_code == 422 and "profilo" in no_profile.json()["detail"]
    body: dict[str, Any] = {"profile_id": str(profile.id)}
    refused = client.post(f"{API}/jobspy/save", json=body, headers=normal_user_token_headers)
    assert refused.status_code == 409 and "termini" in refused.json()["detail"]
    assert db.exec(select(Source).where(Source.profile_id == profile.id, Source.kind == "jobspy")).first() is None
    body["accept_terms"] = True
    for _ in range(2):  # una seconda conferma non duplica la fonte
        assert client.post(f"{API}/jobspy/save", json=body, headers=normal_user_token_headers).status_code == 200
    sources = db.exec(select(Source).where(Source.profile_id == profile.id, Source.kind == "jobspy")).all()
    assert len(sources) == 1 and sources[0].status == "attiva"
    sources[0].status = "disattiva"  # spenta dall'utente: un nuovo «Salva» non la riaccende
    db.add(sources[0])
    db.commit()
    assert client.post(f"{API}/jobspy/save", json=body, headers=normal_user_token_headers).status_code == 200
    db.refresh(sources[0])
    assert sources[0].status == "disattiva"
    entry = db.exec(select(Audit).where(Audit.what == "termini_accettati")).first()
    assert entry is not None and entry.detail and entry.detail["connettore"] == "jobspy"
    check = client.post(f"{API}/jobspy/verify", json=body, headers=normal_user_token_headers).json()
    assert check["ok"] is True  # la lista parte spenta: nessun blocco automatico
    assert sources[0].config["exception"]["text_version"] == 1  # la data dell'accettazione resta con la fonte
    update_settings(db, {"blocked_list": True})
    try:
        check = client.post(f"{API}/jobspy/verify", json=body, headers=normal_user_token_headers).json()
        assert check["ok"] is False and "Lista dei portali" in check["message"]  # accesa dall'utente: resta escluso
    finally:
        update_settings(db, {"blocked_list": False})


def test_indeed_key_only_from_admin_into_vault(client: TestClient, db: Session,
                                               normal_user_token_headers: dict[str, str],
                                               superuser_token_headers: dict[str, str]) -> None:
    body: dict[str, Any] = {"profile_id": str(_profile(db, settings.EMAIL_TEST_USER).id), "accept_terms": True,
                            "values": {"chiave": INDEED_KEY}}
    refused = client.post(f"{API}/jobspy/save", json=body, headers=normal_user_token_headers)
    assert refused.status_code == 403 and "amministratore" in refused.json()["detail"]
    assert not vault.has_secret("api:indeed")
    admin_body = {**body, "profile_id": str(_profile(db, settings.FIRST_SUPERUSER).id)}
    admin = client.post(f"{API}/jobspy/save", json=admin_body, headers=superuser_token_headers)
    assert admin.status_code == 200, admin.text
    assert vault.get_secret("api:indeed") == INDEED_KEY and INDEED_KEY not in admin.text
    body["values"] = {"chiave": ""}  # la chiave è dell'amministratore: l'utente aggiunge la fonte senza scriverla
    assert client.post(f"{API}/jobspy/save", json=body, headers=normal_user_token_headers).status_code == 200
    page = client.get(f"{settings.API_V1_STR}/catalog/connettori", headers=normal_user_token_headers).text
    assert "api:indeed" not in page and INDEED_KEY not in page


def test_email_and_url_fields_are_checked(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    from searchjob.catalog import connector_setup
    from searchjob.catalog.connectors import ConnectorField, ConnectorSpec

    bad = client.post(f"{API}/gmail/verify", json={"values": {"indirizzo": "non-una-mail", "password": FAKE_PASSWORD}},
                      headers=normal_user_token_headers)
    assert bad.status_code == 422 and "Indirizzo email" in bad.json()["detail"]
    field = ConnectorField(id="indirizzo", etichetta="Indirizzo", tipo="url", facoltativo=True)
    spec = ConnectorSpec(nome="Prova", tipo="mcp_remoto", url="{indirizzo}", campi=[field])
    check = connector_setup._values  # noqa: SLF001 - controllo diretto: nessuna voce della libreria ha un campo url
    assert check(spec, {"indirizzo": "https://mcp.example.com/"}, admin=False)["indirizzo"] == "https://mcp.example.com/"
    assert check(spec, {"indirizzo": ""}, admin=False) == {"indirizzo": ""}  # facoltativo vuoto: nessun errore
    assert check(spec, {"indirizzo": "http://localhost:3000/mcp"}, admin=True)["indirizzo"].startswith("http://")
    for url, admin in (("http://mcp.example.com/", True), ("ftp://example.com", True), ("non un url", True),
                       ("http://localhost:3000/mcp", False), ("http://192.168.1.10/mcp", True)):
        with pytest.raises(connector_setup.SetupError) as exc:
            check(spec, {"indirizzo": url}, admin=admin)
        assert "Indirizzo" in exc.value.message


def test_unknown_custom_and_locked_vault(client: TestClient, normal_user_token_headers: dict[str, str],
                                         superuser_token_headers: dict[str, str]) -> None:
    assert client.post(f"{API}/inesistente/verify", json={}, headers=normal_user_token_headers).status_code == 404
    assert client.post(f"{API}/personalizzato/save", json={}, headers=normal_user_token_headers).status_code == 400
    vault.lock()
    r = client.post(f"{API}/tavily/save", json={"values": {"chiave": FAKE_KEY}}, headers=superuser_token_headers)
    assert r.status_code != 423  # R9, decisione D: la chiave di una fonte sta nel livello che il blocco non chiude
    assert client.post(f"{API}/tavily/verify", json={}, headers={}).status_code == 401
