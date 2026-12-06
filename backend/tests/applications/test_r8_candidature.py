"""R8: «Elimina bozza», titolo e lettera modificabili prima di «Conferma», candidatura fatta fuori. Solo dati finti."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session, select

from searchjob.applications import preview
from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job

API = settings.API_V1_STR


def _profile(client: Any, h: dict[str, str]) -> uuid.UUID:
    return uuid.UUID(client.post(f"{API}/profiles/", json={"name": f"R8 {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"])


def _app(db: Session, pid: uuid.UUID, **kw: Any) -> Application:
    job = Job(profile_id=pid, data={"title": "Magazziniere", "company": "Acme Finta"})
    db.add(job)
    db.commit()
    app = Application(profile_id=pid, job_id=job.id, **kw)
    db.add(app)
    db.commit()
    return app


def _with_preview(db: Session, app: Application) -> None:
    preview.save(db, app, channel="email", recipient="hr@azienda-finta.example", subject="Candidatura: Magazziniere",
                 body="Gentili signori,\nvi scrivo.", attachments=["CV.pdf"], kinds=["cv"])
    db.commit()


def test_delete_draft_removes_the_application_not_the_job(client: Any, superuser_token_headers: dict[str, str],
                                                          db: Session) -> None:
    app = _app(db, _profile(client, superuser_token_headers), status="anteprima")
    job_id, app_id = app.job_id, app.id
    r = client.delete(f"{API}/applications/{app.id}", headers=superuser_token_headers)
    assert r.status_code == 200
    db.expire_all()
    assert db.get(Application, app_id) is None
    assert db.get(Job, job_id) is not None  # l'annuncio resta tra gli annunci


def test_delete_refuses_sent_and_running_applications(client: Any, superuser_token_headers: dict[str, str],
                                                      db: Session) -> None:
    pid = _profile(client, superuser_token_headers)
    for status in ("inviata", "colloquio", "preparazione", "in_compilazione"):
        app = _app(db, pid, status=status, sent_at=datetime.now(UTC) if status == "inviata" else None)
        assert client.delete(f"{API}/applications/{app.id}", headers=superuser_token_headers).status_code == 409
        db.expire_all()
        assert db.get(Application, app.id) is not None


def test_delete_is_only_for_the_owner(client: Any, superuser_token_headers: dict[str, str],
                                      normal_user_token_headers: dict[str, str], db: Session) -> None:
    app = _app(db, _profile(client, superuser_token_headers), status="anteprima")
    assert client.delete(f"{API}/applications/{app.id}", headers=normal_user_token_headers).status_code in (403, 404)
    db.expire_all()
    assert db.get(Application, app.id) is not None


def test_edit_preview_makes_a_new_preview_with_the_new_text(client: Any, superuser_token_headers: dict[str, str],
                                                            db: Session) -> None:
    app = _app(db, _profile(client, superuser_token_headers), status="anteprima")
    _with_preview(db, app)
    old = preview.latest(db, app)
    assert old is not None
    r = client.put(f"{API}/applications/{app.id}/preview", headers=superuser_token_headers,
                   json={"preview_id": str(old.id), "subject": "Il mio titolo", "body": "La mia lettera"})
    assert r.status_code == 200
    shown = r.json()["preview"]
    assert shown["subject"] == "Il mio titolo" and shown["body"] == "La mia lettera"
    assert shown["id"] != str(old.id)  # «Conferma» deve citare l'anteprima nuova, quella che l'utente ha rivisto
    assert shown["recipient"] == "hr@azienda-finta.example" and shown["attachments"] == ["CV.pdf"]


def test_edit_with_an_old_preview_id_is_refused(client: Any, superuser_token_headers: dict[str, str],
                                                db: Session) -> None:
    app = _app(db, _profile(client, superuser_token_headers), status="anteprima")
    _with_preview(db, app)
    r = client.put(f"{API}/applications/{app.id}/preview", headers=superuser_token_headers,
                   json={"preview_id": str(uuid.uuid4()), "subject": "x", "body": "y"})
    assert r.status_code == 409


def test_edit_refuses_an_empty_letter_and_a_sent_application(client: Any, superuser_token_headers: dict[str, str],
                                                             db: Session) -> None:
    app = _app(db, _profile(client, superuser_token_headers), status="anteprima")
    _with_preview(db, app)
    old = preview.latest(db, app)
    assert old is not None
    body = {"preview_id": str(old.id), "subject": "ok", "body": "   "}
    assert client.put(f"{API}/applications/{app.id}/preview", json=body, headers=superuser_token_headers).status_code == 422
    sent = _app(db, app.profile_id, status="inviata", sent_at=datetime.now(UTC))
    assert client.put(f"{API}/applications/{sent.id}/preview", json={**body, "body": "testo"},
                      headers=superuser_token_headers).status_code == 409


def test_outside_application_is_a_sent_one_marked_by_the_user(client: Any, superuser_token_headers: dict[str, str],
                                                              db: Session) -> None:
    pid = _profile(client, superuser_token_headers)
    r = client.post(f"{API}/profiles/{pid}/applications/outside", headers=superuser_token_headers,
                    json={"title": "Cameriere", "company": "Trattoria Finta", "channel": "passaparola",
                          "day": "2026-11-20"})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "inviata" and out["self_reported"] is True and out["channel"] == "fuori:passaparola"
    assert out["sent_at"].startswith("2026-11-20") and out["title"] == "Cameriere"
    job = db.get(Job, uuid.UUID(out["job_id"]))
    assert job is not None and job.source == "fuori"
    listed = client.get(f"{API}/profiles/{pid}/jobs", headers=superuser_token_headers).json()
    assert all(x["job"]["id"] != out["job_id"] for x in listed)  # non è un annuncio da valutare


def test_outside_application_needs_a_known_channel_and_no_future_day(client: Any,
                                                                    superuser_token_headers: dict[str, str]) -> None:
    pid = _profile(client, superuser_token_headers)
    url = f"{API}/profiles/{pid}/applications/outside"
    base = {"title": "Cameriere", "company": "Trattoria Finta", "channel": "telefono", "day": "2026-11-20"}
    assert client.post(url, json={**base, "channel": "piccione"}, headers=superuser_token_headers).status_code == 422
    assert client.post(url, json={**base, "day": "2999-01-01"}, headers=superuser_token_headers).status_code == 422
    assert client.post(url, json={**base, "title": " ", "company": ""}, headers=superuser_token_headers).status_code == 422


def test_a_real_application_is_not_self_reported(client: Any, superuser_token_headers: dict[str, str],
                                                 db: Session) -> None:
    pid = _profile(client, superuser_token_headers)
    _app(db, pid, status="serve_intervento", channel="email")
    items = client.get(f"{API}/profiles/{pid}/applications", headers=superuser_token_headers).json()
    assert [x["self_reported"] for x in items] == [False]
    assert len(db.exec(select(Application).where(Application.profile_id == pid)).all()) == 1
