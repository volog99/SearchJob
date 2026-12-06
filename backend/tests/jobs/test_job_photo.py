"""R8 (F28): la foto di un annuncio si legge sul PC e il testo entra come un annuncio incollato. Solo dati finti."""

import io
import uuid
from typing import Any

import pytest
from PIL import Image

from searchjob.api.routes import jobs as jobs_routes
from searchjob.core.config import settings

API = settings.API_V1_STR


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (40, 40), "white").save(out, format="PNG")
    return out.getvalue()


def _profile(client: Any, h: dict[str, str]) -> str:
    return client.post(f"{API}/profiles/", json={"name": f"Foto {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]


def test_photo_text_goes_to_the_import_as_pasted_text(client: Any, superuser_token_headers: dict[str, str],
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[dict[str, Any]] = []
    monkeypatch.setattr(jobs_routes, "photo_text", lambda session, profile, data: "Cercasi cameriere, Trattoria Finta")
    monkeypatch.setattr(jobs_routes.tasks, "submit", lambda kind, payload, **kw: sent.append(payload) or {"id": "t1"})
    pid = _profile(client, superuser_token_headers)
    r = client.post(f"{API}/profiles/{pid}/jobs/photo", headers=superuser_token_headers,
                    files={"file": ("annuncio.png", _png(), "image/png")})
    assert r.status_code == 200, r.text
    assert sent and sent[0]["text"] == "Cercasi cameriere, Trattoria Finta" and sent[0]["url"] is None


def test_photo_that_cannot_be_read_says_so_in_italian(client: Any, superuser_token_headers: dict[str, str],
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jobs_routes, "photo_text", lambda session, profile, data: "  ")
    pid = _profile(client, superuser_token_headers)
    r = client.post(f"{API}/profiles/{pid}/jobs/photo", headers=superuser_token_headers,
                    files={"file": ("annuncio.png", _png(), "image/png")})
    assert r.status_code == 422 and "incolla il testo" in r.json()["detail"]


def test_photo_refuses_what_is_not_an_image(client: Any, superuser_token_headers: dict[str, str]) -> None:
    pid = _profile(client, superuser_token_headers)
    r = client.post(f"{API}/profiles/{pid}/jobs/photo", headers=superuser_token_headers,
                    files={"file": ("a.png", b"MZ\x90\x00 non una foto", "image/png")})
    assert r.status_code == 422 and "foto" in r.json()["detail"].lower()


def test_photo_too_big_is_refused(client: Any, superuser_token_headers: dict[str, str]) -> None:
    pid = _profile(client, superuser_token_headers)
    r = client.post(f"{API}/profiles/{pid}/jobs/photo", headers=superuser_token_headers,
                    files={"file": ("a.png", _png() + b"0" * (11 * 1024 * 1024), "image/png")})
    assert r.status_code == 413
