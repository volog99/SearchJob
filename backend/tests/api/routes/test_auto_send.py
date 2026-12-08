"""Interfaccia dell'invio automatico (tappa I10, spec §8). Solo dati finti."""

import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.applications import privacy_note
from searchjob.applications.forms.models import FormRecipe
from searchjob.applications.forms.recipe import NO_ATS
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.answers import (
    Answer,
    AnswerAlias,
    add_pending_question,
    upsert_answer,
)
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings

API = settings.API_V1_STR
Headers = dict[str, str]


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = Profile(owner_id=owner.id, name="Finto")
    db.add(profile)
    db.commit()
    return profile


def _app(db: Session, profile: Profile, **fields: object) -> Application:
    job = Job(profile_id=profile.id, status="pronto", raw_text="x", data={"title": "Ruolo", "company": "Finta"})
    db.add(job)
    db.flush()
    app = Application(profile_id=profile.id, job_id=job.id, **fields)
    db.add(app)
    db.add(ApplicationEvent(application_id=app.id, kind="invio_in_corso"))
    db.commit()
    return app


def test_boss_says_it_left(client: TestClient, superuser_token_headers: Headers, db: Session) -> None:
    app = _app(db, _profile(db), status="serve_intervento", outcome="incerto", reason="boh")
    url = f"{API}/applications/{app.id}/outcome"
    out = client.post(url, headers=superuser_token_headers, json={"sent": True}).json()
    assert (out["status"], out["outcome"], out["reason"]) == ("inviata", "confermata", None)
    assert out["sent_at"]
    # secondo clic, o clic opposto in ritardo: nulla da decidere
    assert client.post(url, headers=superuser_token_headers, json={"sent": False}).status_code == 409


def test_boss_asks_to_send_again(client: TestClient, superuser_token_headers: Headers, db: Session,
                                 monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from searchjob.api.routes import auto_send

    calls = []

    def fake(session: Session, profile: Profile, job_id: uuid.UUID, **kwargs: object) -> Application:
        calls.append(kwargs)
        return session.exec(select(Application).where(Application.job_id == job_id)).one()

    monkeypatch.setattr(auto_send, "quick_apply", fake)
    app = _app(db, _profile(db), status="inviata", outcome="incerto", sent_at=datetime.now(UTC))
    out = client.post(f"{API}/applications/{app.id}/outcome", headers=superuser_token_headers,
                      json={"sent": False}).json()
    assert (out["outcome"], out["sent_at"], out["status"]) == (None, None, "serve_intervento")
    assert calls[0]["resend"] is True and not calls[0].get("confirmed")  # prepara: parte solo da «Conferma»


def test_no_second_send_if_the_company_replied(client: TestClient, superuser_token_headers: Headers,
                                               db: Session) -> None:
    app = _app(db, _profile(db), status="serve_intervento", outcome="incerto")
    db.add(ApplicationEvent(application_id=app.id, kind="risposta_conferma"))
    db.commit()
    res = client.post(f"{API}/applications/{app.id}/outcome", headers=superuser_token_headers, json={"sent": False})
    assert res.status_code == 409
    db.refresh(app)
    assert app.outcome == "incerto"


def test_outcome_of_another_user_is_refused(client: TestClient, normal_user_token_headers: Headers,
                                            db: Session) -> None:
    app = _app(db, _profile(db), status="serve_intervento", outcome="incerto")
    res = client.post(f"{API}/applications/{app.id}/outcome", headers=normal_user_token_headers, json={"sent": True})
    assert res.status_code in (403, 404)


def _recipe(db: Session, owner_id: uuid.UUID, version: int = 1, tenant: str = "") -> FormRecipe:
    step = {"fields": [{"key": "k", "canonical": "telefono", "name": "Cellulare", "mapped_by": "llm", "role": "textbox", "kind": "text", "required": True,
                        "locators": [{"by": "label", "value": "Cellulare"}]}],
            "advance": {"by": "role", "value": "button", "name": "Invia"}, "end_signal": "", "fp_seq": [],
            "fp_strict": "x"}
    row = FormRecipe(owner_id=owner_id, ats="greenhouse", tenant=tenant or uuid.uuid4().hex, version=version,
                     steps=[step])
    db.add(row)
    db.commit()
    return row


def test_learned_forms_confirm_and_forget(client: TestClient, superuser_token_headers: Headers, db: Session) -> None:
    owner = _profile(db).owner_id
    old = _recipe(db, owner)
    row = _recipe(db, owner, version=2, tenant=old.tenant)
    h = superuser_token_headers
    mine = [r for r in client.get(f"{API}/form-recipes", headers=h).json() if r["tenant"] == row.tenant]
    assert [(r["version"], r["status"], r["pending"]) for r in mine] == [
        (2, "nuova", [{"name": "Cellulare", "canonical": "telefono"}])]
    assert client.post(f"{API}/form-recipes/{old.id}/confirm", headers=h).status_code == 409  # versione superata
    assert client.post(f"{API}/form-recipes/{row.id}/confirm", headers=h).json()["pending"] == []
    tenant = row.tenant
    assert client.delete(f"{API}/form-recipes/{row.id}", headers=h).status_code == 200
    db.expire_all()
    assert db.exec(select(FormRecipe).where(FormRecipe.tenant == tenant)).all() == []


def test_recipes_of_another_user_are_invisible(client: TestClient, normal_user_token_headers: Headers,
                                               db: Session) -> None:
    row = _recipe(db, _profile(db).owner_id)
    h = normal_user_token_headers
    assert row.tenant not in [r["tenant"] for r in client.get(f"{API}/form-recipes", headers=h).json()]
    assert client.post(f"{API}/form-recipes/{row.id}/confirm", headers=h).status_code == 404
    assert client.delete(f"{API}/form-recipes/{row.id}", headers=h).status_code == 404


def test_alias_is_proposed_and_confirmed(client: TestClient, superuser_token_headers: Headers, db: Session) -> None:
    profile = _profile(db)
    known = upsert_answer(db, profile.id, "Quando puoi iniziare a lavorare?", "Subito")
    pending = add_pending_question(db, profile.id, "Quando puoi cominciare a lavorare?")
    h, base = superuser_token_headers, f"{API}/profiles/{profile.id}/answers"
    assert client.get(f"{base}/suggestions", headers=h).json() == [
        {"pending_id": str(pending.id), "answer_id": str(known.id), "question": known.question, "answer": "Subito"}]
    pending_id, known_id = pending.id, known.id
    res = client.post(f"{base}/{pending_id}/alias", headers=h, json={"answer_id": str(known_id)})
    assert res.status_code == 200
    db.expire_all()
    assert db.get(Answer, pending_id) is None
    assert db.exec(select(AnswerAlias).where(AnswerAlias.profile_id == profile.id)).one().answer_id == known_id


def test_alias_refuses_foreign_ids_and_empty_bank(client: TestClient, superuser_token_headers: Headers,
                                                  db: Session) -> None:
    profile, other = _profile(db), _profile(db)
    h, base = superuser_token_headers, f"{API}/profiles/{profile.id}/answers"
    assert client.get(f"{base}/suggestions", headers=h).json() == []  # banca vuota
    pending = add_pending_question(db, profile.id, "Hai la patente B?")
    foreign = upsert_answer(db, other.id, "Hai la patente B?", "Sì")
    assert client.post(f"{base}/{pending.id}/alias", headers=h, json={"answer_id": str(foreign.id)}).status_code == 404


def test_privacy_note_text(client: TestClient, superuser_token_headers: Headers, db: Session) -> None:
    profile, url = _profile(db), f"{API}/settings/app"
    h = superuser_token_headers
    try:
        res = client.put(url, headers=h, json={"privacy_note": "Informativa breve:\nscrivimi per i dettagli."})
        assert res.status_code == 200
        db.expire_all()
        line = privacy_note.line(db)
        assert line == "Trattamento dei dati: Informativa breve: scrivimi per i dettagli."
        body = privacy_note.with_note(db, profile.id, "hr@finta.it", "Buongiorno.")
        assert body == f"Buongiorno.\n\n{line}"
        assert privacy_note.split_note(body, line)[0] == "Buongiorno."
        assert privacy_note.split_note(f"x\n\n{privacy_note.LINE}", line)[0] == "x"  # anteprime di prima
        # falso positivo: una frase del genere nella lettera resta nella lettera, sottoposta ai controlli
        invented = "Trattamento dei dati: ho dieci anni di esperienza."
        assert privacy_note.split_note(invented, line) == (invented, "")
        assert client.put(url, headers=h, json={"privacy_note": "x" * 601}).status_code == 422
        client.put(url, headers=h, json={"privacy_note": "   "})
        db.expire_all()
        assert privacy_note.line(db) == privacy_note.LINE  # vuoto: testo di serie
    finally:
        update_settings(db, {"privacy_note": None}, log=False)


def test_learned_forms_show_the_company_name(client: TestClient, superuser_token_headers: Headers,
                                             db: Session) -> None:
    profile = _profile(db)
    tenant = f"sito-{uuid.uuid4().hex[:12]}.example"
    app = _app(db, profile, status="inviata")
    job = db.get(Job, app.job_id)
    assert job is not None
    job.data = {"company": "Ditta Finta", "apply_url": f"https://{tenant}/candidati"}
    row = FormRecipe(owner_id=profile.owner_id, ats=NO_ATS, tenant=tenant, version=1)
    db.add(job)
    db.add(row)
    db.commit()
    listed = client.get(f"{API}/form-recipes", headers=superuser_token_headers).json()
    assert next(r["company"] for r in listed if r["tenant"] == tenant) == "Ditta Finta"
    client.delete(f"{API}/form-recipes/{row.id}", headers=superuser_token_headers)
