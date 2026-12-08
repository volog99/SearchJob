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
        (7, 24, 30, 10)
    assert first.daily_apply_cap == 3 and first.min_apply_score == 75 and first.portals == {}  # §6.3, scelta 2A
    assert first.notify_above_threshold is True and first.weekly_summary_email is False
    assert db.exec(select(AppSettings)).all() == []  # leggere non scrive
    update_settings(db, {})
    update_settings(db, {})
    assert len(db.exec(select(AppSettings)).all()) == 1


def test_threshold_used_by_search(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    s = get_settings(db)
    s.score_threshold = 10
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
    assert client.get(API, headers=normal_user_token_headers).json()["score_threshold"] == 7
    assert client.put(API, json={"score_threshold": 8}, headers=normal_user_token_headers).status_code == 403
    for bad in ({"score_threshold": 11}, {"score_threshold": 0}, {"search_every_hours": 0}, {"followup_days": -1},
                {"portals": {"monster": True}}):
        assert client.put(API, json=bad, headers=superuser_token_headers).status_code == 422, bad
    r = client.put(API, json={"score_threshold": 8, "portals": {"linkedin": True}}, headers=superuser_token_headers)
    assert r.json()["score_threshold"] == 8 and r.json()["portals"] == {"linkedin": True}
    assert r.json()["followup_days"] == 10  # i campi non inviati restano com'erano


def test_null_resets_default(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    client.put(API, json={"followup_days": 20, "daily_apply_cap": 5}, headers=h)
    r = client.put(API, data=json.dumps({"followup_days": None, "daily_apply_cap": None}),
                   headers={**h, "Content-Type": "application/json"}).json()
    assert r["followup_days"] == 10 and r["daily_apply_cap"] == 3  # il limite di serie, non «nessun limite»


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


@pytest.mark.parametrize("vote,above", [(7, 1), (8, 0)])
def test_threshold_is_a_vote_not_a_score(db: Session, monkeypatch: pytest.MonkeyPatch, vote: int, above: int) -> None:
    """L'annuncio da 74 punti ha voto 7: sopra la soglia 7, sotto la soglia 8 (da 75 punti)."""
    update_settings(db, {"score_threshold": vote})
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name="Soglia voto")  # type: ignore[union-attr]
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    monkeypatch.setattr(runner, "provider_factory", lambda conn: _Scorer())
    monkeypatch.setattr(search, "link_dead", lambda url, client=None: False)
    register_adapter(_FakeAdapter(f"t_soglia_voto{vote}", [{"title": "Magazziniere", "company": "A"}]))
    db.add(Source(profile_id=profile.id, kind=f"t_soglia_voto{vote}"))
    db.commit()
    assert search.run_search(db, profile).above_threshold == above


def test_new_defaults_of_the_redesign(db: Session) -> None:
    cfg = get_settings(db)
    assert (cfg.auto_apply, cfg.auto_apply_daily_cap, cfg.auto_apply_min_vote) == (False, 3, 8)
    assert cfg.spont_daily_cap == 5 and cfg.experiments_enabled is False
    assert cfg.criteria_levels["w.km"] == 3 and len(cfg.criteria_levels) == 14
    assert cfg.reliability_levels["a.old"] == 2 and len(cfg.reliability_levels) == 10
    assert AppSettings().criteria_levels is not AppSettings().criteria_levels  # mai lo stesso dizionario


def test_levels_validated_merged_and_reset(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    for bad in ({"criteria_levels": {"w.ct": 4}}, {"criteria_levels": {"a.old": 1}},
                {"reliability_levels": {"w.ct": 1}}, {"reliability_levels": {"a.old": -1}},
                {"auto_apply_daily_cap": 0}, {"auto_apply_min_vote": 11},
                {"auto_apply": True, "auto_apply_daily_cap": None},  # «Da solo» invia: voto e tetto obbligatori
                {"auto_apply": True, "auto_apply_min_vote": None}):
        assert client.put(API, json=bad, headers=h).status_code == 422, bad
    r = client.put(API, json={"criteria_levels": {"w.ct": 0}, "auto_apply": True}, headers=h)
    assert r.json()["criteria_levels"]["w.ct"] == 0 and r.json()["criteria_levels"]["w.km"] == 3  # si unisce
    assert r.json()["auto_apply"] is True
    r = client.put(API, json={"criteria_levels": {}}, headers=h)  # vuoto non rompe nulla
    assert r.status_code == 200 and r.json()["criteria_levels"]["w.ct"] == 0
    r = client.post(f"{API}/reset", json={"section": "valutazione"}, headers=h)
    assert r.json()["criteria_levels"]["w.ct"] == 2
    r = client.post(f"{API}/reset", json={"section": "candidature"}, headers=h)
    assert r.json()["auto_apply"] is False


def test_auto_send_available_after_i11_and_off_by_default(client: TestClient,
                                                          superuser_token_headers: dict[str, str],
                                                          normal_user_token_headers: dict[str, str]) -> None:
    """Dopo I11 (spec dell'invio §6.3) tutti i pezzi ci sono: niente messaggio, ma «Da solo» resta spento di serie
    e invia solo se il capo lo accende."""
    h = superuser_token_headers
    client.post(f"{API}/reset", json={"section": "candidature"}, headers=h)
    r = client.get(f"{API}/auto-send", headers=normal_user_token_headers)
    assert r.status_code == 200 and (r.json()["available"], r.json()["enabled"]) == (True, False)
    try:
        client.put(API, json={"auto_apply": True}, headers=h)
        r = client.get(f"{API}/auto-send", headers=normal_user_token_headers)
        assert (r.json()["available"], r.json()["enabled"]) == (True, True)
    finally:
        client.put(API, json={"auto_apply": False}, headers=h)


def test_auto_send_not_available_with_a_missing_piece(client: TestClient, superuser_token_headers: dict[str, str],
                                                      normal_user_token_headers: dict[str, str], db: Session,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    """Se un percorso nuovo aggiunge un pezzo non ancora registrato, Impostazioni lo dice e la coda resta com'è."""
    from searchjob.applications import auto_apply, gate

    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES - {"accensione"})
    h = superuser_token_headers
    client.put(API, json={"auto_apply": True}, headers=h)
    r = client.get(f"{API}/auto-send", headers=normal_user_token_headers)
    assert r.status_code == 200 and r.json() == {"available": False, "enabled": False, "export_blocked": False}
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = Profile(owner_id=owner.id, name="Coda invariata")
    db.add(profile)
    db.commit()
    try:
        assert auto_apply.send_due(db, profile) == []
    finally:
        client.put(API, json={"auto_apply": False}, headers=h)
