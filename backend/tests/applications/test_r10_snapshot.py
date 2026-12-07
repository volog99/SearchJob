"""R10a: il CV come inviato e la copia congelata dell'annuncio restano sulla candidatura. Solo dati finti."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlmodel import Session

from searchjob.applications.snapshot import freeze
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.profiles.models import Profile
from tests.applications.test_r8_candidature import _app, _profile
from tests.applications.test_send_confirmation import (  # noqa: F401  (fixture condivisa)
    SHEET,
    _job,
    mail,
)
from tests.applications.test_send_confirmation import _profile as _real_profile
from tests.fakes.fake_mailer import FakeMailer

API = settings.API_V1_STR


def test_send_keeps_the_cv_and_a_frozen_copy_of_the_posting(client: Any, superuser_token_headers: dict[str, str],
                                                            db: Session, mail: FakeMailer) -> None:  # noqa: F811
    h = superuser_token_headers
    client.put(f"{API}/settings/mail", headers=h, json={"address": "candidature.finte@example.com",
                                                       "smtp_host": "smtp.example.com", "password": "app-finta"})
    profile = _real_profile(client, h, db)
    profile.sheet = SHEET
    db.add(profile)
    db.commit()
    job = _job(db, profile, {"apply_channel": "email", "apply_email": "hr@azienda-finta.example",
                             "description": "Si cerca un carrellista, turni."})
    out = client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=h).json()
    assert client.get(f"{API}/applications/{out['id']}/cv", headers=h).status_code == 404  # bozza: nessun CV inviato
    sent = client.post(f"{API}/applications/{out['id']}/send", headers=h, json={"preview_id": out["preview"]["id"]})
    assert sent.status_code == 200 and sent.json()["has_cv"] is True
    cv = client.get(f"{API}/applications/{out['id']}/cv", headers=h)
    assert cv.status_code == 200 and cv.headers["content-type"] == "application/pdf"
    assert cv.content.startswith(b"%PDF")
    # l'annuncio cambia o sparisce: la pagina mostra ancora quello inviato
    db.expire_all()
    stored = db.get(Job, job.id)
    assert stored is not None
    stored.data = {**stored.data, "description": "Testo nuovo, tutt'altro lavoro"}
    db.add(stored)
    db.commit()
    posting = client.get(f"{API}/applications/{out['id']}/posting", headers=h).json()
    assert posting["text"] == "Si cerca un carrellista, turni." and posting["frozen"] is True


def test_posting_without_a_snapshot_reads_the_job_and_cv_is_404(client: Any, superuser_token_headers: dict[str, str],
                                                                db: Session) -> None:
    app = _app(db, _profile(client, superuser_token_headers), status="inviata", sent_at=datetime.now(UTC))
    assert client.get(f"{API}/applications/{app.id}/cv", headers=superuser_token_headers).status_code == 404
    posting = client.get(f"{API}/applications/{app.id}/posting", headers=superuser_token_headers).json()
    assert posting["frozen"] is False and posting["company"] == "Acme Finta"


def test_cv_of_another_user_is_404(client: Any, superuser_token_headers: dict[str, str],
                                   normal_user_token_headers: dict[str, str], db: Session,
                                   monkeypatch: Any) -> None:
    from searchjob.applications import snapshot

    app = _app(db, _profile(client, superuser_token_headers), status="inviata", sent_at=datetime.now(UTC))
    app.cv_snapshot = "finto.pdf"  # un CV salvato c'è: il 404 deve venire dalla proprietà, non dal file mancante
    db.add(app)
    db.commit()
    monkeypatch.setattr(snapshot, "read_cv", lambda _app: b"%PDF-1.4 finto")
    assert client.get(f"{API}/applications/{app.id}/cv", headers=superuser_token_headers).status_code == 200
    assert client.get(f"{API}/applications/{app.id}/cv", headers=normal_user_token_headers).status_code == 404
    assert client.get(f"{API}/applications/{uuid.uuid4()}/cv", headers=superuser_token_headers).status_code == 404


def test_freeze_without_cv_bytes_still_freezes_the_posting(db: Session, client: Any,
                                                           superuser_token_headers: dict[str, str]) -> None:
    app = _app(db, _profile(client, superuser_token_headers))
    job = db.get(Job, app.job_id)
    assert job is not None
    freeze(app, job, None)
    assert app.cv_snapshot is None and app.job_snapshot and app.job_snapshot["company"] == "Acme Finta"


def test_deleting_the_profile_removes_the_sent_cv_file(client: Any, superuser_token_headers: dict[str, str],
                                                       db: Session, mail: FakeMailer) -> None:  # noqa: F811
    from searchjob.core import files

    pid = _profile(client, superuser_token_headers)
    app = _app(db, pid, status="inviata", sent_at=datetime.now(UTC))
    freeze(app, db.get(Job, app.job_id), b"%PDF-finto")
    db.add(app)
    db.commit()
    path = files._safe_path(app.cv_snapshot or "")
    assert path.exists()
    name = db.get(Profile, pid).name  # type: ignore[union-attr]
    assert client.delete(f"{API}/profiles/{pid}", params={"confirm": name},
                         headers=superuser_token_headers).status_code == 200
    assert not path.exists()
