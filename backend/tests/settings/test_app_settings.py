import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.api.routes.app_settings import AppSettingsIn
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.jobs import search
from searchjob.jobs.models import JobMatch, SearchRun, Source
from searchjob.jobs.sources import register_adapter
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings
from searchjob.settings.service import get_settings, update_settings
from tests.jobs.test_search import _FakeAdapter, _Scorer

API = f"{settings.API_V1_STR}/settings/app"


@pytest.fixture(autouse=True)
def _reset(db: Session) -> Any:
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.commit()
    yield
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.commit()


def test_defaults_without_writing_and_row_created_once(db: Session) -> None:
    first = get_settings(db)
    assert (first.score_threshold, first.search_every_hours, first.discovery_every_days, first.followup_days) == \
        (70, 24, 30, 10)
    assert first.daily_apply_cap is None and first.min_apply_score is None and first.portals == {}
    assert first.notify_above_threshold is True and first.weekly_summary_email is False
    assert db.exec(select(AppSettings)).all() == []  # leggere non scrive
    update_settings(db, {})
    update_settings(db, {})
    assert len(db.exec(select(AppSettings)).all()) == 1


def test_threshold_used_by_search(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    s = get_settings(db)
    s.score_threshold = 95
    db.add(s)
    db.commit()
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Soglia")  # type: ignore[union-attr]
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    scorer = _Scorer()
    monkeypatch.setattr(runner, "provider_factory", lambda conn: scorer)
    monkeypatch.setattr(search, "link_dead", lambda url, client=None: False)
    register_adapter(_FakeAdapter("t_soglia", [{"title": "Magazziniere", "company": "A"}]))
    db.add(Source(profile_id=profile.id, kind="t_soglia"))
    db.commit()
    run = search.run_search(db, profile)
    assert run.scored == 1 and run.above_threshold == 0 and scorer.calls == ["lotto"]
    assert not db.exec(select(JobMatch).where(JobMatch.profile_id == profile.id)).one().deep


def test_frequency_used_by_schedule(db: Session) -> None:
    s = get_settings(db)
    s.search_every_hours = 72
    db.add(s)
    db.commit()
    db.exec(delete(tasks.Task))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Frequenza")  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    db.add(SearchRun(profile_id=p.id, status="completata", started_at=datetime.now(UTC) - timedelta(hours=30)))
    db.commit()
    search.schedule_due()
    queued = [t.payload["profile_id"] for t in db.exec(select(tasks.Task).where(tasks.Task.kind == "search.run"))]
    assert str(p.id) not in queued


def test_put_admin_only_and_validated(client: TestClient, superuser_token_headers: dict[str, str],
                                      normal_user_token_headers: dict[str, str]) -> None:
    assert client.get(API, headers=normal_user_token_headers).json()["score_threshold"] == 70
    assert client.put(API, json={"score_threshold": 80}, headers=normal_user_token_headers).status_code == 403
    for bad in ({"score_threshold": 101}, {"search_every_hours": 0}, {"followup_days": -1},
                {"portals": {"monster": True}}):
        assert client.put(API, json=bad, headers=superuser_token_headers).status_code == 422, bad
    r = client.put(API, json={"score_threshold": 80, "portals": {"linkedin": True}}, headers=superuser_token_headers)
    assert r.json()["score_threshold"] == 80 and r.json()["portals"] == {"linkedin": True}
    assert r.json()["followup_days"] == 10  # i campi non inviati restano com'erano


def test_null_resets_default(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    client.put(API, json={"followup_days": 20, "daily_apply_cap": 5}, headers=h)
    r = client.put(API, data=json.dumps({"followup_days": None, "daily_apply_cap": None}),
                   headers={**h, "Content-Type": "application/json"}).json()
    assert r["followup_days"] == 10 and r["daily_apply_cap"] is None


def test_routing_url_only_http(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    assert client.put(API, json={"routing_url": "ftp://server.finto"}, headers=h).status_code == 422
    assert client.put(API, json={"routing_url": "https://osrm.finto.it/"}, headers=h).json()["routing_url"] == \
        "https://osrm.finto.it"
    assert client.put(API, json={"routing_url": None}, headers=h).json()["routing_url"] is None


SETTINGS_TS = Path(__file__).parents[3] / "frontend" / "src" / "components" / "Settings"
# indice dei campi: settingsFields.ts e un file per sezione in fields/
FIELDS_TEXT = " ".join(p.read_text(encoding="utf-8")
                        for p in [SETTINGS_TS / "settingsFields.ts", *sorted((SETTINGS_TS / "fields").glob("*.ts"))])


def test_every_frontend_field_is_accepted_by_the_api() -> None:
    """Ogni numero o interruttore delle Impostazioni si salva con PUT /settings/app (falsi «Salvato»)."""
    keys = set(re.findall(r'\b[ns]\(\s*"([a-z_]+)"', FIELDS_TEXT))
    missing = keys - set(AppSettingsIn.model_fields)
    assert keys and not missing, sorted(missing)


def test_unknown_field_is_refused(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    """Un campo che l'API non conosce non deve dare 200 (il frontend mostrerebbe «Salvato»)."""
    assert client.put(API, json={"campo_finto": True}, headers=superuser_token_headers).status_code == 422


@pytest.mark.parametrize(("key", "value", "default"), [
    ("show_technical", True, False),
    ("auto_accept_proposals", False, True),
    ("auto_ai_monthly_cap_eur", 5.5, 2.0),
    ("auto_ai_monthly_cap_eur", 0, 2.0),
])
def test_put_then_get_keeps_the_value(client: TestClient, superuser_token_headers: dict[str, str],
                                      key: str, value: Any, default: Any) -> None:
    h = superuser_token_headers
    assert client.put(API, json={key: value}, headers=h).status_code == 200
    assert client.get(API, headers=h).json()[key] == value
    assert client.put(API, json={key: None}, headers=h).status_code == 200  # vuoto = predefinito
    assert client.get(API, headers=h).json()[key] == default


def test_auto_ai_cap_validated(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    for bad in (-1, 101):
        r = client.put(API, json={"auto_ai_monthly_cap_eur": bad}, headers=superuser_token_headers)
        assert r.status_code == 422
