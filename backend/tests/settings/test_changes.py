"""F51: ogni impostazione cambiata finisce nel registro, con Annulla per voce, esportazione e importazione."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.core.config import settings
from searchjob.settings.models import AppSettings, SettingChange
from searchjob.settings.service import get_settings

API = f"{settings.API_V1_STR}/settings"


@pytest.fixture(autouse=True)
def _reset(db: Session) -> Any:
    for t in (SettingChange, AppSettings):
        db.exec(delete(t))  # type: ignore[call-overload]
    db.commit()
    yield
    for t in (SettingChange, AppSettings):
        db.exec(delete(t))  # type: ignore[call-overload]
    db.commit()


def _put(client: TestClient, headers: dict[str, str], body: dict[str, Any]) -> None:
    assert client.put(f"{API}/app", json=body, headers=headers).status_code == 200


def _rows(client: TestClient, headers: dict[str, str], query: str = "") -> list[dict[str, Any]]:
    r = client.get(f"{API}/changes{query}", headers=headers)
    assert r.status_code == 200
    return r.json()


def test_a_change_is_logged_with_before_after_and_section(client: TestClient,
                                                           superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    _put(client, h, {"score_threshold": 8})
    [row] = _rows(client, h)
    assert (row["key"], row["before"], row["after"], row["section"]) == ("score_threshold", 7, 8, "valutazione")
    assert row["who"] and row["status"] == "annullabile"


def test_same_value_is_not_logged(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    _put(client, superuser_token_headers, {"score_threshold": 7})
    assert _rows(client, superuser_token_headers) == []


def test_level_change_logs_only_the_touched_criterion(client: TestClient,
                                                      superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    _put(client, h, {"criteria_levels": {"w.km": 2}})
    [row] = _rows(client, h)
    assert (row["key"], row["sub"], row["before"], row["after"]) == ("criteria_levels", "w.km", 3, 2)


def test_filter_by_section(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    _put(client, h, {"score_threshold": 8, "followup_days": 4})
    assert [r["key"] for r in _rows(client, h, "?section=candidature")] == ["followup_days"]
    assert len(_rows(client, h)) == 2


def test_undo_restores_the_value_and_marks_the_row(client: TestClient, superuser_token_headers: dict[str, str],
                                                   db: Session) -> None:
    h = superuser_token_headers
    _put(client, h, {"criteria_levels": {"w.km": 1}})
    [row] = _rows(client, h)
    r = client.post(f"{API}/changes/{row['id']}/undo", headers=h)
    assert r.status_code == 200
    assert get_settings(db).criteria_levels["w.km"] == 3
    assert _rows(client, h)[0]["status"] == "annullata"
    assert client.post(f"{API}/changes/{row['id']}/undo", headers=h).status_code == 409


def test_undo_is_blocked_when_the_value_changed_again(client: TestClient,
                                                      superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    _put(client, h, {"score_threshold": 8})
    _put(client, h, {"score_threshold": 9})
    old, new = sorted(_rows(client, h), key=lambda r: r["after"])
    assert old["status"] == "bloccata" and new["status"] == "annullabile"
    r = client.post(f"{API}/changes/{old['id']}/undo", headers=h)
    assert r.status_code == 409 and "dopo" in r.json()["detail"]


def test_export_has_no_keys_or_personal_data_and_import_previews_then_applies(
        client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    _put(client, h, {"score_threshold": 9, "routing_url": "https://r.example.org"})
    exported = client.get(f"{API}/export", headers=h).json()
    assert exported["score_threshold"] == 9
    assert not {"id", "onboarding_done", "places_usage"} & set(exported)
    assert settings.FIRST_SUPERUSER not in str(exported)
    _put(client, h, {"score_threshold": 5})
    preview = client.post(f"{API}/import", json={"values": exported, "apply": False}, headers=h).json()
    assert {"key": "score_threshold", "before": 5, "after": 9} in [
        {k: p[k] for k in ("key", "before", "after")} for p in preview["changes"]]
    assert get_settings(db).score_threshold == 5  # l'anteprima non scrive
    done = client.post(f"{API}/import", json={"values": exported, "apply": True}, headers=h).json()
    assert done["applied"] == len(preview["changes"]) and get_settings(db).score_threshold == 9


def test_import_ignores_unknown_and_invalid_values(client: TestClient,
                                                   superuser_token_headers: dict[str, str]) -> None:
    r = client.post(f"{API}/import", headers=superuser_token_headers,
                    json={"values": {"inventato": 1, "score_threshold": 99, "id": 5}, "apply": True})
    assert r.status_code == 200 and r.json()["applied"] == 0 and len(r.json()["skipped"]) == 3


def test_normal_user_cannot_undo_or_import(client: TestClient, normal_user_token_headers: dict[str, str]) -> None:
    assert client.post(f"{API}/changes/{'0' * 8}-0000-0000-0000-{'0' * 12}/undo",
                       headers=normal_user_token_headers).status_code == 403
    assert client.post(f"{API}/import", json={"values": {}, "apply": True},
                       headers=normal_user_token_headers).status_code == 403


def test_levels_catalog_covers_every_criterion_with_text_and_points(client: TestClient,
                                                                   superuser_token_headers: dict[str, str]) -> None:
    from searchjob.jobs.levels import POINTS

    rows = client.get(f"{API}/levels", headers=superuser_token_headers).json()
    assert {r["key"] for r in rows} == set(POINTS)
    for r in rows:
        assert r["label"] and r["group"] and r["points"] == list(POINTS[r["key"]]) and r["sign"] in ("+", "−", "tetto")
    assert next(r for r in rows if r["key"] == "w.req")["sign"] == "tetto"


def test_undo_of_a_new_entry_removes_it_instead_of_writing_none(client: TestClient,
                                                                superuser_token_headers: dict[str, str],
                                                                db: Session) -> None:
    from searchjob.settings.service import update_settings

    h = superuser_token_headers
    for key, sub, value in (("criteria_levels", "w.nuovo", 2), ("portals", "nuovo", True),
                            ("notify_events", "nuovo", True)):
        current = getattr(get_settings(db), key)
        assert sub not in current
        update_settings(db, {key: {sub: value}}, who="t")
        db.expire_all()
        row = next(r for r in _rows(client, h) if r["sub"] == sub)
        assert row["before"] is None
        assert client.post(f"{API}/changes/{row['id']}/undo", headers=h).status_code == 200
        db.expire_all()
        assert sub not in getattr(get_settings(db), key)


def test_import_applies_the_normalized_value(client: TestClient, superuser_token_headers: dict[str, str],
                                             db: Session) -> None:
    h = superuser_token_headers
    r = client.post(f"{API}/import", json={"values": {"score_threshold": "5"}, "apply": True}, headers=h)
    assert r.status_code == 200 and r.json()["applied"] == 1
    assert get_settings(db).score_threshold == 5 and isinstance(get_settings(db).score_threshold, int)
    assert r.json()["changes"][0]["after"] == 5


def test_log_never_shows_the_admin_email(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    _put(client, h, {"score_threshold": 8})
    [row] = _rows(client, h)
    assert "@" not in row["who"] and row["who"]


def test_import_skips_internal_and_unknown_entries(client: TestClient, superuser_token_headers: dict[str, str],
                                                   db: Session) -> None:
    r = client.post(f"{API}/import", headers=superuser_token_headers,
                    json={"values": {"onboarding_done": True, "inventato": 1}, "apply": True}).json()
    assert r["applied"] == 0 and {s["key"] for s in r["skipped"]} == {"onboarding_done", "inventato"}
    assert get_settings(db).onboarding_done is False


def test_log_shows_only_the_last_30_days(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    from datetime import UTC, datetime, timedelta

    h = superuser_token_headers
    _put(client, h, {"score_threshold": 8})
    old = db.exec(select(SettingChange)).first()
    assert old is not None
    db.add(SettingChange(section=old.section, key=old.key, before=1, after=2, who="x",
                         at=datetime.now(UTC) - timedelta(days=45)))
    db.commit()
    assert len(_rows(client, h)) == 1  # la voce di 45 giorni fa non c'è: la dicitura «ultimi 30 giorni» è vera
