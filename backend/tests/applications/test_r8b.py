"""R8b: «Candidati» crea solo la bozza, «Nota» della candidatura fuori, tipo ed esito del colloquio. Dati finti."""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlmodel import Session, select

from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.obligations.journal import journal
from tests.applications.test_r8_candidature import _app, _profile
from tests.applications.test_send_confirmation import (  # noqa: F401  (fixture condivisa)
    SHEET,
    _job,
    mail,
)
from tests.applications.test_send_confirmation import _profile as _real_profile
from tests.fakes.fake_mailer import FakeMailer

API = settings.API_V1_STR


def test_candidati_creates_only_the_draft_and_sends_nothing(client: Any, superuser_token_headers: dict[str, str],
                                                            db: Session, mail: FakeMailer) -> None:  # noqa: F811
    """Un clic su «Candidati» prepara la bozza: senza «Conferma» nessuna email parte, né ora né dopo."""
    h = superuser_token_headers
    client.put(f"{API}/settings/mail", headers=h, json={"address": "candidature.finte@example.com",
                                                       "smtp_host": "smtp.example.com", "password": "app-finta"})
    profile = _real_profile(client, h, db)
    profile.sheet = SHEET
    db.add(profile)
    db.commit()
    job = _job(db, profile, {"apply_channel": "email", "apply_email": "hr@azienda-finta.example"})
    out = client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=h)
    assert out.status_code == 200 and out.json()["status"] == "anteprima" and out.json()["sent_at"] is None
    again = client.post(f"{API}/profiles/{profile.id}/jobs/{job.id}/apply", headers=h)  # secondo clic: stessa bozza
    assert again.json()["id"] == out.json()["id"]
    client.get(f"{API}/profiles/{profile.id}/applications", headers=h)
    assert mail.sent == []
    db.expire_all()
    app = db.exec(select(Application).where(Application.profile_id == profile.id)).one()
    assert app.sent_at is None and app.status == "anteprima"
    # l'invio parte solo con «Conferma» che cita l'anteprima rivista
    sent = client.post(f"{API}/applications/{out.json()['id']}/send", headers=h,
                       json={"preview_id": out.json()["preview"]["id"]})
    assert sent.status_code == 200 and len(mail.sent) == 1


def test_outside_note_is_saved_and_empty_is_fine(client: Any, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    url = f"{API}/profiles/{pid}/applications/outside"
    base = {"title": "Cuoco", "company": "Trattoria Finta", "channel": "passaparola", "day": "2026-11-20"}
    with_note = client.post(url, headers=h, json={**base, "note": "Mi ha segnalato Anna, richiamare lunedì"})
    assert with_note.status_code == 200 and with_note.json()["note"] == "Mi ha segnalato Anna, richiamare lunedì"
    empty = client.post(url, headers=h, json={**base, "note": "   "})
    assert empty.status_code == 200 and empty.json()["note"] is None
    missing = client.post(url, headers=h, json=base)
    assert missing.status_code == 200 and missing.json()["note"] is None
    too_long = client.post(url, headers=h, json={**base, "note": "x" * 2001})
    assert too_long.status_code == 422


def test_outside_application_is_sent_by_the_boss(client: Any, superuser_token_headers: dict[str, str],
                                                 db: Session) -> None:
    """Fatta fuori da SearchJob: l'ha mandata il capo («Andamento» la conta tra le sue)."""
    h = superuser_token_headers
    url = f"{API}/profiles/{_profile(client, h)}/applications/outside"
    r = client.post(url, headers=h, json={"title": "Cuoco", "company": "Trattoria Finta", "channel": "passaparola",
                                          "day": "2026-11-20"})
    app = db.get(Application, uuid.UUID(r.json()["id"]))
    assert app is not None and app.sent_by == "capo"


def test_interview_kind_and_outcome(client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    app = _app(db, _profile(client, h), status="colloquio")
    url = f"{API}/applications/{app.id}/interview/details"
    r = client.put(url, headers=h, json={"kind": "tecnico", "kind_why": "Il ruolo chiede il patentino"})
    assert r.status_code == 200 and r.json()["interview_kind"] == "tecnico"
    assert r.json()["interview_kind_why"] == "Il ruolo chiede il patentino"
    done = client.put(url, headers=h, json={"kind": "tecnico", "outcome": "bene", "notes": "Domande sul carrello"})
    assert done.json()["interview_outcome"] == "bene" and done.json()["interview_notes"] == "Domande sul carrello"
    assert client.put(url, headers=h, json={"kind": "inventato"}).status_code == 422
    assert client.put(url, headers=h, json={"outcome": "ottimo"}).status_code == 422
    untouched = client.put(url, headers=h, json={})  # nessun campo inviato: non cambia nulla e non rompe nulla
    assert untouched.status_code == 200 and untouched.json()["interview_kind"] == "tecnico"
    assert untouched.json()["interview_notes"] == "Domande sul carrello"
    only_outcome = client.put(url, headers=h, json={"outcome": "male"}).json()  # le note non si cancellano
    assert only_outcome["interview_outcome"] == "male" and only_outcome["interview_notes"] == "Domande sul carrello"
    assert only_outcome["interview_kind"] == "tecnico"
    cleared = client.put(url, headers=h, json={"kind": None, "outcome": None, "notes": None})
    assert cleared.status_code == 200 and cleared.json()["interview_kind"] is None
    assert cleared.json()["interview_notes"] is None and cleared.json()["interview_kind_why"] is None
    db.expire_all()
    kinds = [e.kind for e in db.exec(select(ApplicationEvent).where(ApplicationEvent.application_id == app.id))]
    assert "esito_colloquio" in kinds


def test_interview_details_only_for_the_owner(client: Any, superuser_token_headers: dict[str, str],
                                              normal_user_token_headers: dict[str, str], db: Session) -> None:
    app = _app(db, _profile(client, superuser_token_headers), status="colloquio")
    r = client.put(f"{API}/applications/{app.id}/interview/details", headers=normal_user_token_headers,
                   json={"kind": "gruppo"})
    assert r.status_code in (403, 404)
    db.expire_all()
    assert db.get(Application, app.id).interview_kind is None  # type: ignore[union-attr]


def test_register_has_the_interview_outcome_and_the_offer(client: Any, superuser_token_headers: dict[str, str],
                                                          db: Session) -> None:
    from searchjob.profiles.models import Profile

    h = superuser_token_headers
    pid = _profile(client, h)
    app = _app(db, pid, status="colloquio")
    client.put(f"{API}/applications/{app.id}/interview", headers=h, json={"interview_at": "2026-11-20T10:00:00+01:00"})
    client.put(f"{API}/applications/{app.id}/interview/details", headers=h, json={"outcome": "cosi_cosi"})
    db.expire_all()
    profile = db.get(Profile, pid)
    rows = journal(db, profile, date(2026, 11, 1), date(2026, 11, 30))
    colloquio = [r for r in rows if r.kind == "Colloquio"]
    assert colloquio and colloquio[0].outcome == "così così"
    offer = _app(db, pid, status="offerta")
    offer.updated_at = datetime(2026, 11, 25, 12, tzinfo=UTC)
    db.add(offer)
    db.commit()
    rows = journal(db, profile, date(2026, 11, 1), date(2026, 11, 30))
    assert any(r.kind == "Offerta" for r in rows)


def test_posting_copy_of_the_announcement(client: Any, superuser_token_headers: dict[str, str], db: Session,
                                          normal_user_token_headers: dict[str, str]) -> None:
    """F26: la copia dell'annuncio (testo salvato) si legge dalla candidatura; senza testo non si inventa nulla."""
    h = superuser_token_headers
    pid = _profile(client, h)
    job = Job(profile_id=pid, url="https://esempio.example/lavoro/1",
              data={"title": "Magazziniere", "company": "Acme Finta", "description": "Carico e scarico merci.",
                    "requirements": ["Patentino carrelli"]})
    db.add(job)
    db.commit()
    app = Application(profile_id=pid, job_id=job.id, status="inviata")
    db.add(app)
    db.commit()
    out = client.get(f"{API}/applications/{app.id}/posting", headers=h)
    assert out.status_code == 200
    body = out.json()
    assert body["text"] == "Carico e scarico merci." and body["requirements"] == ["Patentino carrelli"]
    assert body["url"] == "https://esempio.example/lavoro/1" and body["title"] == "Magazziniere"
    assert client.get(f"{API}/applications/{app.id}/posting", headers=normal_user_token_headers).status_code == 404
    bare = _app(db, pid, status="inviata")  # annuncio senza testo (es. candidatura fatta fuori)
    empty = client.get(f"{API}/applications/{bare.id}/posting", headers=h).json()
    assert empty["text"] is None and empty["requirements"] == []
