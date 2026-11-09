"""Proposte di «Cerca con il sistema»: «Aggiungi alla mia libreria» e «Scarta» (spec Selezione rapida §4)."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.catalog.decisions import CatalogDecision
from searchjob.core.config import settings
from searchjob.jobs import websearch
from searchjob.jobs.websearch import WebResult

API = f"{settings.API_V1_STR}/catalog"
SOURCE = "https://github.com/esempio/mcp-calendario"
PROPOSAL = {"label": "MCP Calendario", "description": "Server MCP per il calendario", "source": SOURCE,
            "kind": "mcp_locale", "permissions": ["lettura"], "risks": ["codice di terzi"]}


class _Web:
    last_error = None

    def search(self, _query: str, max_results: int = 10) -> list[WebResult]:
        return [WebResult(url=SOURCE, title="MCP Calendario"), WebResult(url="https://example.com/altro", title="Altro")]


@pytest.fixture(autouse=True)
def _clean(db: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(websearch, "get_backend", lambda: _Web())
    yield
    db.exec(delete(CatalogDecision))  # type: ignore[call-overload]
    db.commit()


def _search(client: TestClient, headers: dict[str, str]) -> list[str | None]:
    body = client.post(f"{API}/connettori/system-search", json={"q": "calendario"}, headers=headers).json()
    return [p["source"] for p in body["proposals"]]


def test_dismissed_proposal_is_not_shown_again_only_to_that_user(client: TestClient, db: Session,
                                                                 normal_user_token_headers: dict[str, str],
                                                                 superuser_token_headers: dict[str, str]) -> None:
    assert SOURCE in _search(client, normal_user_token_headers)
    r = client.post(f"{API}/connettori/proposals/dismiss", json={"proposal": PROPOSAL},
                    headers=normal_user_token_headers)
    assert r.status_code == 200 and r.json()["status"] == "scartata", r.text
    assert _search(client, normal_user_token_headers) == ["https://example.com/altro"]
    assert SOURCE in _search(client, superuser_token_headers)
    old = db.exec(select(CatalogDecision)).one()
    old.created_at = datetime.now(UTC) - timedelta(days=91)  # dopo 90 giorni si ripropone
    db.add(old)
    db.commit()
    assert SOURCE in _search(client, normal_user_token_headers)


def test_accept_is_recorded_once_and_installs_nothing(client: TestClient, db: Session,
                                                     normal_user_token_headers: dict[str, str]) -> None:
    first = client.post(f"{API}/connettori/proposals/accept", json={"proposal": PROPOSAL},
                        headers=normal_user_token_headers)
    assert first.status_code == 200 and first.json()["status"] == "accettata", first.text
    again = client.post(f"{API}/connettori/proposals/accept", json={"proposal": PROPOSAL},
                        headers=normal_user_token_headers)
    assert again.json()["id"] == first.json()["id"]
    assert first.json()["data"]["risks"] == ["codice di terzi"]
    assert len(db.exec(select(CatalogDecision)).all()) == 1


def test_proposal_without_source_and_errors(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    bare = client.post(f"{API}/plugin/proposals/dismiss", json={"proposal": {"label": "Solo nome"}},
                       headers=normal_user_token_headers)
    assert bare.status_code == 200 and bare.json()["key"] == "Solo nome"
    assert client.post(f"{API}/inesistente/proposals/accept", json={"proposal": PROPOSAL},
                       headers=normal_user_token_headers).status_code == 404
    assert client.post(f"{API}/provider/proposals/accept", json={"proposal": PROPOSAL},
                       headers=normal_user_token_headers).status_code == 400
    assert client.post(f"{API}/connettori/proposals/accept", json={"proposal": {"label": " "}},
                       headers=normal_user_token_headers).status_code == 422
    assert client.post(f"{API}/connettori/proposals/accept", json={"proposal": PROPOSAL}).status_code == 401
