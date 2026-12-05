"""API carriera (T14): ruoli vicini da ESCO in locale e revisione di LinkedIn, con gli stati che l'interfaccia spiega."""

import uuid

import pytest
from fastapi.testclient import TestClient

from searchjob.ai.runner import AllModelsFailed
from searchjob.api.routes import career
from searchjob.core.config import settings
from tests.jobs.test_related_roles import vicini  # noqa: F401  (fixture: ESCO finto in locale)

API = settings.API_V1_STR


def _profile(client: TestClient, h: dict[str, str]) -> str:
    return str(client.post(f"{API}/profiles/", json={"name": f"Car {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"])


@pytest.mark.usefixtures("vicini")
def test_related_roles_from_preferences_and_explicit_role(client: TestClient,
                                                          normal_user_token_headers: dict[str, str]) -> None:
    h = normal_user_token_headers
    pid = _profile(client, h)
    empty = client.get(f"{API}/profiles/{pid}/related-roles", headers=h)
    assert empty.status_code == 200 and empty.json()["status"] == "no_role"  # profilo vuoto: si spiega, nulla si rompe
    client.put(f"{API}/profiles/{pid}/preferences", headers=h, json={"roles_wanted": ["Magazziniere"]})
    body = client.get(f"{API}/profiles/{pid}/related-roles", headers=h).json()
    assert body["status"] == "ok" and [r["label"] for r in body["items"]] == ["addetto alle spedizioni", "carrellista"]
    other = client.get(f"{API}/profiles/{pid}/related-roles", headers=h, params={"role": "carrellista"}).json()
    assert other["occupation"] == "carrellista"


def test_linkedin_review_errors_are_explained(client: TestClient, normal_user_token_headers: dict[str, str],
                                              monkeypatch: pytest.MonkeyPatch) -> None:
    h = normal_user_token_headers
    pid = _profile(client, h)
    url = f"{API}/profiles/{pid}/linkedin-review"
    r = client.post(url, headers=h, json={})
    assert r.status_code == 422 and "Preferenze" in r.json()["detail"]  # nessun ruolo: nessuna chiamata all'AI

    def down(*_: object) -> None:
        raise AllModelsFailed("nessun modello collegato")

    monkeypatch.setattr(career, "review", down)
    r = client.post(url, headers=h, json={"titolo": "Magazziniere"})
    assert r.status_code == 502 and r.json()["detail"].startswith("AI non disponibile")
