"""Bozza della risposta a un'offerta (spec Profilo a mano §3): si salva senza AI e non va mai all'AI."""

import json
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core.config import settings
from searchjob.offers import negotiate
from searchjob.offers.models import OfferDetails
from searchjob.offers.service import update_offer
from searchjob.profiles.models import Profile

from .test_api import _offer
from .test_service import _offer as _offer_for
from .test_service import profile  # noqa: F401 - fixture condivisa

API = settings.API_V1_STR


def _pid(client: TestClient, h: dict[str, str]) -> str:
    return client.post(f"{API}/profiles/", json={"name": f"Bozza {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]


def test_reply_draft_saved_and_read_back(client: TestClient, superuser_token_headers: dict[str, str],
                                         db: Session) -> None:
    h = superuser_token_headers
    pid = _pid(client, h)
    app = _offer(db, pid)
    url = f"{API}/applications/{app.id}/offer"
    saved = client.put(url, json={"bozza": "Grazie, accetto volentieri."}, headers=h).json()
    assert saved["bozza"] == "Grazie, accetto volentieri." and saved["bozza_at"]
    assert "bozza" not in saved["origine"] and "bozza_at" not in saved["origine"]  # non è un dato dell'offerta
    cmp = client.get(f"{API}/profiles/{pid}/offers/compare", params={"ids": [str(app.id)]}, headers=h).json()
    assert cmp["columns"][0]["details"]["bozza"] == "Grazie, accetto volentieri."
    for empty in ("", "   "):
        out = client.put(url, json={"bozza": empty}, headers=h).json()
        assert out["bozza"] is None and "bozza" not in out["origine"]


def test_reply_draft_limits_and_owner(client: TestClient, superuser_token_headers: dict[str, str],
                                      normal_user_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    app = _offer(db, _pid(client, h))
    url = f"{API}/applications/{app.id}/offer"
    assert client.put(url, json={"bozza": "x" * 5000}, headers=h).status_code == 200
    r = client.put(url, json={"bozza": "x" * 5001}, headers=h)
    assert r.status_code == 422 and "Testo troppo lungo (massimo 5.000 caratteri)" in r.text
    assert client.put(url, json={"bozza": "altro"}, headers=normal_user_token_headers).status_code == 404
    db.expire_all()
    assert db.get(OfferDetails, app.id).bozza == "x" * 5000  # type: ignore[union-attr]


def test_ai_payload_never_contains_reply_draft(db: Session, profile: Profile,  # noqa: F811
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    app = _offer_for(db, profile, salary_min=27000, salary_unit="ral")
    update_offer(db, app, {"bozza": "Bozza-segreta-Zeta: accetto a 26.500 €"})
    seen: list[Any] = []

    def fake_role(_role: str, payload: dict[str, Any], **_kw: Any) -> dict[str, Any]:
        seen.append(payload)
        return {"paragraphs": ["Grazie per la proposta, il ruolo mi interessa."]}

    monkeypatch.setattr(negotiate, "run_role", fake_role)
    negotiate.draft(db, profile, app.id, cite_others=True)
    sent = json.dumps(seen, ensure_ascii=False)
    assert seen and "Bozza-segreta-Zeta" not in sent and "26.500" not in sent
