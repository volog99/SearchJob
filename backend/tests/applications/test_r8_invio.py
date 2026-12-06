"""R8, lacune di copertura: invio dopo la modifica, altro utente, Elimina bozza con anteprima. Solo dati finti."""

from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, select

from searchjob.applications import preview
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.send import CHANGED
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from tests.applications.test_r8_candidature import _app, _profile, _with_preview
from tests.applications.test_send_confirmation import (  # noqa: F401  (fixture condivisa)
    SHEET,
    _job,
    mail,
)
from tests.applications.test_send_confirmation import _profile as _real_profile
from tests.fakes.fake_mailer import FakeMailer

API = settings.API_V1_STR


def test_send_after_an_edit_needs_the_new_preview_id(client: Any, superuser_token_headers: dict[str, str],
                                                     db: Session, mail: FakeMailer) -> None:  # noqa: F811
    h = superuser_token_headers
    client.put(f"{API}/settings/mail", headers=h, json={"address": "candidature.finte@example.com",
                                                       "smtp_host": "smtp.example.com", "password": "app-finta"})
    profile = _real_profile(client, h, db)
    profile.sheet = SHEET
    db.add(profile)
    db.commit()
    job = _job(db, profile, {"apply_channel": "email", "apply_email": "hr@azienda-finta.example"})
    out = client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=h).json()
    old = out["preview"]["id"]
    edited = client.put(f"{API}/applications/{out['id']}/preview", headers=h,
                        json={"preview_id": old, "subject": "Titolo mio", "body": "Lettera mia, riletta."})
    assert edited.status_code == 200
    new = edited.json()["preview"]["id"]
    assert new != old
    stale = client.post(f"{API}/applications/{out['id']}/send", headers=h, json={"preview_id": old})
    assert stale.status_code == 409 and stale.json()["detail"] == CHANGED and mail.sent == []
    fresh = client.post(f"{API}/applications/{out['id']}/send", headers=h, json={"preview_id": new})
    assert fresh.status_code == 200 and fresh.json()["status"] == "inviata"
    assert [(m["subject"], m["body"]) for m in mail.sent] == [("Titolo mio", "Lettera mia, riletta.")]


def test_other_users_get_404_on_edit_and_outside(client: Any, superuser_token_headers: dict[str, str],
                                                 normal_user_token_headers: dict[str, str], db: Session) -> None:
    pid = _profile(client, superuser_token_headers)
    app = _app(db, pid, status="anteprima")
    _with_preview(db, app)
    shown = preview.latest(db, app)
    assert shown is not None
    r = client.put(f"{API}/applications/{app.id}/preview", headers=normal_user_token_headers,
                   json={"preview_id": str(shown.id), "subject": "x", "body": "y"})
    assert r.status_code == 404
    r = client.post(f"{API}/profiles/{pid}/applications/outside", headers=normal_user_token_headers,
                    json={"title": "Cuoco", "company": "Finta", "channel": "telefono", "day": "2026-11-20"})
    assert r.status_code == 404
    db.expire_all()
    assert db.exec(select(Job).where(Job.profile_id == pid, Job.source == "fuori")).all() == []


def test_delete_draft_in_every_draft_state_with_the_preview_event(client: Any, superuser_token_headers: dict[str, str],
                                                                  db: Session) -> None:
    pid = _profile(client, superuser_token_headers)
    for status in ("anteprima", "pronta", "serve_intervento"):
        app = _app(db, pid, status=status)
        _with_preview(db, app)  # l'evento `anteprima_invio` si cancella con la candidatura (cascata)
        app_id = app.id
        assert client.delete(f"{API}/applications/{app_id}", headers=superuser_token_headers).status_code == 200
        db.expire_all()
        assert db.get(Application, app_id) is None
        assert db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app_id)).all() == []


def test_a_preview_with_a_sent_at_is_not_deletable(client: Any, superuser_token_headers: dict[str, str],
                                                   db: Session) -> None:
    app = _app(db, _profile(client, superuser_token_headers), status="anteprima", sent_at=datetime.now(UTC))
    _with_preview(db, app)
    assert client.delete(f"{API}/applications/{app.id}", headers=superuser_token_headers).status_code == 409
    db.expire_all()
    assert db.get(Application, app.id) is not None


def test_outside_url_must_be_http_and_day_not_too_old(client: Any, superuser_token_headers: dict[str, str]) -> None:
    pid = _profile(client, superuser_token_headers)
    url = f"{API}/profiles/{pid}/applications/outside"
    base = {"title": "Cameriere", "company": "Finta", "channel": "telefono", "day": "2026-11-20"}
    for bad in ("javascript:alert(1)", "file:///etc/passwd", "ftp://x.example"):
        assert client.post(url, json={**base, "url": bad}, headers=superuser_token_headers).status_code == 422
    assert client.post(url, json={**base, "url": "https://sito-finto.example/lavoro"},
                       headers=superuser_token_headers).status_code == 200
    assert client.post(url, json={**base, "day": "1999-01-01"}, headers=superuser_token_headers).status_code == 422


def test_sending_leaves_a_notification_with_a_link(client: Any, superuser_token_headers: dict[str, str], db: Session,
                                                   mail: FakeMailer) -> None:  # noqa: F811
    """F23: dopo ogni invio un avviso con il link alla candidatura."""
    from searchjob.notifications.models import Notification

    h = superuser_token_headers
    client.put(f"{API}/settings/mail", headers=h, json={"address": "candidature.finte@example.com",
                                                       "smtp_host": "smtp.example.com", "password": "app-finta"})
    profile = _real_profile(client, h, db)
    profile.sheet = SHEET
    db.add(profile)
    db.commit()
    job = _job(db, profile, {"apply_channel": "email", "apply_email": "hr@azienda-finta.example"})
    out = client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=h).json()
    sent = client.post(f"{API}/applications/{out['id']}/send", headers=h, json={"preview_id": out["preview"]["id"]})
    assert sent.status_code == 200
    notes = db.exec(select(Notification).where(Notification.profile_id == profile.id,
                                               Notification.kind == "candidatura_inviata")).all()
    assert len(notes) == 1 and notes[0].link == f"/candidature?app={out['id']}" and "Carrellista" in notes[0].title
