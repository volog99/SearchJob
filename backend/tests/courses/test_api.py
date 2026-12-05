"""Route dei corsi (spec Corsi gratuiti §3, §7): ricerca al clic, «Segna come seguito», proprietà."""

import uuid

import pytest
from fastapi.testclient import TestClient

from searchjob.core.config import settings
from searchjob.courses import search as search_mod
from searchjob.jobs.websearch import WebResult

API = settings.API_V1_STR


class _Backend:
    def search(self, query: str, max_results: int = 10) -> list[WebResult]:
        return [WebResult(url="https://www.regione.lombardia.it/c", title="Corso gratuito muletto", snippet="GOL")]


def test_search_and_mark_taken(client: TestClient, superuser_token_headers: dict[str, str],
                               normal_user_token_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(search_mod, "get_backend", lambda: _Backend())
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Corsi API {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    out = client.post(f"{API}/profiles/{pid}/courses/search", json={"gap": "Carrello elevatore"}, headers=h).json()
    assert out["items"][0]["free"] is True and out["notice"]  # comune mancante: ricerca nazionale
    taken = client.post(f"{API}/profiles/{pid}/courses/taken", json={"title": "Corso gratuito muletto"}, headers=h)
    assert taken.status_code == 200
    assert [t["title"] for t in client.get(f"{API}/profiles/{pid}/courses/taken", headers=h).json()] == \
        ["Corso gratuito muletto"]
    assert client.post(f"{API}/profiles/{pid}/courses/search", json={"gap": "x"},
                       headers=normal_user_token_headers).status_code == 404
