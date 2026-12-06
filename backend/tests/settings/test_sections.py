import re
import uuid
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.ai.models import AiSettings
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.notifications.service import notify
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings
from searchjob.settings.sections import INTERNAL_FIELDS, SECTION_FIELDS
from searchjob.settings.service import get_settings, update_settings

API = f"{settings.API_V1_STR}/settings/app"
SETTINGS_TS = Path(__file__).parents[3] / "frontend" / "src" / "components" / "Settings"
# indice dei campi: settingsFields.ts e un file per sezione in fields/
FIELDS_TEXT = " ".join(p.read_text(encoding="utf-8")
                        for p in [SETTINGS_TS / "settingsFields.ts", *sorted((SETTINGS_TS / "fields").glob("*.ts"))])


@pytest.fixture(autouse=True)
def _reset(db: Session) -> Any:
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.commit()
    yield
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.commit()


def test_every_visible_field_has_a_section() -> None:
    placed = [f for fields in SECTION_FIELDS.values() for f in fields]
    assert len(placed) == len(set(placed))  # un campo, una sola sezione
    assert set(AppSettings.model_fields) - INTERNAL_FIELDS == set(placed)


def test_frontend_index_lists_every_field() -> None:
    """La ricerca nelle impostazioni trova ogni campo (§8.1): nessun campo resta senza posto."""
    text = FIELDS_TEXT
    quoted = set(re.findall(r'"([a-z_]+)"', text))
    missing = {f for fields in SECTION_FIELDS.values() for f in fields} - quoted
    assert not missing, f"campi senza posto nelle Impostazioni: {sorted(missing)}"


def test_reset_touches_only_its_section(client: TestClient, superuser_token_headers: dict[str, str],
                                        db: Session) -> None:
    update_settings(db, {"score_threshold": 4, "stale_days": 9, "followup_days": 3,
                         "notify_events": {"risposta": {"app": False}}})
    level = db.get(AiSettings, 1) or AiSettings(id=1)
    level.level = "economico"
    db.add(level)
    db.commit()
    r = client.post(f"{API}/reset", json={"section": "valutazione"}, headers=superuser_token_headers)
    assert r.status_code == 200 and (r.json()["score_threshold"], r.json()["stale_days"]) == (7, 45)
    assert r.json()["followup_days"] == 3 and r.json()["notify_events"] == {"risposta": {"app": False}}
    r = client.post(f"{API}/reset", json={"section": "notifiche"}, headers=superuser_token_headers)
    assert r.json()["notify_events"] == {} and r.json()["followup_days"] == 3
    db.expire_all()
    assert db.get(AiSettings, 1).level == "economico"  # type: ignore[union-attr]
    client.post(f"{API}/reset", json={"section": "ai"}, headers=superuser_token_headers)
    db.expire_all()
    assert db.get(AiSettings, 1).level == "bilanciato"  # type: ignore[union-attr]


def test_reset_rules(client: TestClient, superuser_token_headers: dict[str, str],
                     normal_user_token_headers: dict[str, str]) -> None:
    assert client.post(f"{API}/reset", json={"section": "boh"}, headers=superuser_token_headers).status_code == 422
    assert client.post(f"{API}/reset", json={"section": "ricerca"},
                       headers=normal_user_token_headers).status_code == 403
    assert client.post(f"{API}/reset", json={"section": "generale"}, headers=superuser_token_headers).status_code == 200


def test_put_notify_events_and_reviews(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    body = {"notify_events": {"risposta": {"app": False, "email": True}}, "reviews_reddit": True}
    r = client.put(API, json=body, headers=superuser_token_headers).json()
    assert r["notify_events"]["risposta"] == {"app": False, "email": True} and r["reviews_reddit"] is True
    r = client.put(API, json={"notify_events": None}, headers=superuser_token_headers).json()
    assert r["notify_events"] == {}  # vuoto = tutto acceso
    bad = client.put(API, json={"notify_events": {"risposta": "si"}}, headers=superuser_token_headers)
    assert bad.status_code == 422


def test_notify_respects_switched_off_event(db: Session) -> None:
    owner = db.exec(select(User)).first()
    prof = Profile(owner_id=owner.id, name=f"Eventi {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(prof)
    db.commit()
    profile_id = prof.id
    update_settings(db, {"notify_events": {"risposta": {"app": False}}})
    assert notify(db, profile_id, "risposta", "Risposta da Rossi srl") is None
    assert notify(db, profile_id, "colloquio", "Colloquio domani") is not None  # altri eventi: accesi
    update_settings(db, {"notify_events": None})  # i dizionari si uniscono: null azzera
    assert notify(db, profile_id, "risposta", "Risposta da Rossi srl") is not None
    assert get_settings(db).notify_events == {}
    db.exec(delete(Notification).where(Notification.profile_id == profile_id))  # type: ignore[call-overload]
    db.delete(prof)
    db.commit()
