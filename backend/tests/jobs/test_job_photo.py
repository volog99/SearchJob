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
    monkeypatch.setattr(jobs_routes, "photo_text", lambda session, prof, data, cloud_ok=False: "Cercasi cameriere, Trattoria Finta")
    monkeypatch.setattr(jobs_routes.tasks, "submit", lambda kind, payload, **kw: sent.append(payload) or {"id": "t1"})
    pid = _profile(client, superuser_token_headers)
    r = client.post(f"{API}/profiles/{pid}/jobs/photo", headers=superuser_token_headers,
                    files={"file": ("annuncio.png", _png(), "image/png")})
    assert r.status_code == 200, r.text
    assert sent and sent[0]["text"] == "Cercasi cameriere, Trattoria Finta" and sent[0]["url"] is None


def test_photo_that_cannot_be_read_says_so_in_italian(client: Any, superuser_token_headers: dict[str, str],
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jobs_routes, "photo_text", lambda session, prof, data, cloud_ok=False: "  ")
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


# --- la foto non lascia il PC senza conferma (errore R8-7, Grave) ---

from datetime import UTC, datetime  # noqa: E402

from sqlmodel import Session, delete  # noqa: E402

from searchjob.ai import runner  # noqa: E402
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting  # noqa: E402
from searchjob.documents import vision  # noqa: E402
from searchjob.jobs import photo as photo_mod  # noqa: E402
from searchjob.profiles.models import Profile  # noqa: E402
from tests.documents.test_ingest import profile  # noqa: E402, F401  (fixture condivisa)
from tests.fakes.fake_provider import FakeProvider  # noqa: E402
from tests.utils.docs import make_png  # noqa: E402

READ = '{"testo": "Cercasi gommista a Lodi"}'


@pytest.fixture()
def cloud_only(db: Session, monkeypatch: pytest.MonkeyPatch) -> Any:
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.add(RoleSetting(role=vision.ROLE, chosen_at=datetime.now(UTC)))
    db.commit()
    out = {"cloud": FakeProvider([READ] * 3)}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: out[conn.label])
    yield out
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()


def test_photo_without_confirmation_makes_no_cloud_call(db: Session, profile: Profile, cloud_only: Any) -> None:  # noqa: F811
    assert photo_mod.photo_text(db, profile, make_png()) == ""
    assert cloud_only["cloud"].calls == []
    assert photo_mod.cloud_possible(db, profile)


def test_photo_with_confirmation_goes_to_the_cloud(db: Session, profile: Profile, cloud_only: Any) -> None:  # noqa: F811
    text = photo_mod.photo_text(db, profile, make_png(), cloud_ok=True)
    assert text == "Cercasi gommista a Lodi" and len(cloud_only["cloud"].sent_images()) == 1


def test_endpoint_asks_for_confirmation_instead_of_calling_the_cloud(
        client: Any, superuser_token_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[bool] = []
    monkeypatch.setattr(jobs_routes, "photo_text", lambda s, p, d, cloud_ok=False: seen.append(cloud_ok) or "")
    monkeypatch.setattr(jobs_routes, "cloud_possible", lambda s, p: True)
    pid = _profile(client, superuser_token_headers)
    r = client.post(f"{API}/profiles/{pid}/jobs/photo", headers=superuser_token_headers,
                    files={"file": ("a.png", _png(), "image/png")})
    assert r.status_code == 409 and "conferma" in r.json()["detail"].lower() and seen == [False]
    r = client.post(f"{API}/profiles/{pid}/jobs/photo?cloud=true", headers=superuser_token_headers,
                    files={"file": ("a.png", _png(), "image/png")})
    assert seen == [False, True] and r.status_code == 422  # letta con conferma, ma nulla da leggere


def test_photo_with_an_empty_profile_still_reads(client: Any, superuser_token_headers: dict[str, str],
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    """Nessun campo del profilo è obbligatorio: un profilo appena creato non rompe la foto."""
    sent: list[dict[str, Any]] = []
    monkeypatch.setattr(jobs_routes, "photo_text", lambda s, p, d, cloud_ok=False: "Cercasi cuoco")
    monkeypatch.setattr(jobs_routes.tasks, "submit", lambda kind, payload, **kw: sent.append(payload) or {"id": "t1"})
    pid = _profile(client, superuser_token_headers)
    r = client.post(f"{API}/profiles/{pid}/jobs/photo", headers=superuser_token_headers,
                    files={"file": ("a.png", _png(), "image/png")})
    assert r.status_code == 200 and sent[0]["text"] == "Cercasi cuoco"
