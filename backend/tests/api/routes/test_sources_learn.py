"""Rotte di «Impara un sito» (F56): solo il proprietario, polling con eventi nuovi, risposte, anteprima, «Rifai
accesso» e «Dimentica credenziali». Il lavoro in background è sostituito da un registro delle partenze. Dati finti."""

import uuid
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.jobs import site_learn_run, site_session
from searchjob.jobs import site_learning as sl
from searchjob.jobs.models import Source, SourceRecipe
from searchjob.profiles.models import Profile

API = settings.API_V1_STR
SECRET = "cookie-segreto-0123456789"


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch, db: Session) -> list[uuid.UUID]:
    calls: list[uuid.UUID] = []
    monkeypatch.setattr(site_learn_run, "start", lambda lid, **kw: calls.append(lid) or True)
    monkeypatch.setattr(site_learn_run, "running", lambda lid: False)
    vault.reset()
    vault.setup("password-test")
    return calls


def _source(client: TestClient, h: dict[str, str], db: Session, url: str | None = "https://ditta-finta.it/lavora"
            ) -> Source:
    pid = client.post(f"{API}/profiles/", json={"name": f"Impara {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    src = Source(profile_id=uuid.UUID(pid), kind="portale", name="Ditta Finta", status="proposta",
                 config={"url": url} if url else {})
    db.add(src)
    db.commit()
    return src


def test_start_then_poll_with_new_events_only(client: TestClient, normal_user_token_headers: dict[str, str],
                                              db: Session, started: list[uuid.UUID]) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    r = client.post(f"{API}/sources/{src.id}/learn", json={"login_url": "https://ditta-finta.it/accedi"}, headers=h)
    assert r.status_code == 200 and r.json()["status"] == "avvio" and len(started) == 1
    first = r.json()
    assert first["events"] and first["last_n"] == first["events"][-1]["n"] and first["needs_attention"] is False
    again = client.get(f"{API}/sources/{src.id}/learn", params={"after": first["last_n"]}, headers=h).json()
    assert again["events"] == [] and again["last_n"] == first["last_n"]
    resumed = client.post(f"{API}/sources/{src.id}/learn", json={}, headers=h).json()  # riprende, non ricomincia
    assert resumed["last_n"] == first["last_n"] and len(started) == 2


def test_attention_flag_for_question_and_preview(client: TestClient, normal_user_token_headers: dict[str, str],
                                                 db: Session, started: list[uuid.UUID]) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    row = sl.SiteLearning(source_id=src.id, profile_id=src.profile_id, status="in_pausa", question="Confermi?")
    db.add(row)
    db.commit()
    listing = client.get(f"{API}/profiles/{src.profile_id}/learning", headers=h).json()
    assert [(i["source_id"], i["needs_attention"]) for i in listing] == [(str(src.id), True)]
    assert listing[0]["can_resume"] is True


def test_other_user_gets_404_everywhere(client: TestClient, normal_user_token_headers: dict[str, str],
                                        superuser_token_headers: dict[str, str], db: Session,
                                        started: list[uuid.UUID]) -> None:
    src = _source(client, normal_user_token_headers, db)
    other = superuser_token_headers  # nemmeno l'amministratore vede l'accesso di un altro
    base = f"{API}/sources/{src.id}"
    assert client.post(f"{base}/learn", json={}, headers=other).status_code == 404
    assert client.get(f"{base}/learn", headers=other).status_code == 404
    assert client.post(f"{base}/learn/answer", json={"answer": "si"}, headers=other).status_code == 404
    assert client.post(f"{base}/learn/confirm", json={"accept": True}, headers=other).status_code == 404
    assert client.post(f"{base}/learn/redo-login", headers=other).status_code == 404
    assert client.delete(f"{base}/session", headers=other).status_code == 404
    assert client.get(f"{API}/profiles/{src.profile_id}/learning", headers=other).status_code == 404
    assert started == []


def test_login_url_must_be_http(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                                started: list[uuid.UUID]) -> None:
    src = _source(client, normal_user_token_headers, db)
    r = client.post(f"{API}/sources/{src.id}/learn", json={"login_url": "javascript:alert(1)"},
                    headers=normal_user_token_headers)
    assert r.status_code == 422 and started == []
    assert client.post(f"{API}/sources/{_source(client, normal_user_token_headers, db, None).id}/learn", json={},
                       headers=normal_user_token_headers).status_code == 422  # fonte senza indirizzo


def test_answer_and_cancel(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                           started: list[uuid.UUID]) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    db.add(sl.SiteLearning(source_id=src.id, profile_id=src.profile_id, status="in_pausa", step="lettura",
                           question="Costa circa 3000 token: confermi?"))
    db.commit()
    r = client.post(f"{API}/sources/{src.id}/learn/answer", json={"answer": "si"}, headers=h)
    assert r.status_code == 200 and started  # la pausa è senza thread: riparte
    db.expire_all()
    assert sl.for_source(db, src.id).confirmed is True  # type: ignore[union-attr]
    r = client.post(f"{API}/sources/{src.id}/learn/answer", json={"answer": "annulla"}, headers=h)
    assert r.json()["status"] == "annullata"
    assert client.post(f"{API}/sources/{src.id}/learn/answer", json={"answer": "si"}, headers=h).status_code == 409


def test_confirm_activates_or_discards(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                                       started: list[uuid.UUID]) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    assert client.post(f"{API}/sources/{src.id}/learn/confirm", json={"accept": True}, headers=h).status_code == 404
    db.add(sl.SiteLearning(source_id=src.id, profile_id=src.profile_id, status="anteprima", step="ricetta"))
    db.commit()
    r = client.post(f"{API}/sources/{src.id}/learn/confirm", json={"accept": True}, headers=h)
    assert r.json()["status"] == "finita"
    db.expire_all()
    assert db.get(Source, src.id).status == "attiva"  # type: ignore[union-attr]


def test_forget_credentials_and_redo_login(client: TestClient, normal_user_token_headers: dict[str, str],
                                           db: Session, started: list[uuid.UUID]) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    site_session.save(src.id, [{"name": "sid", "value": SECRET, "domain": "ditta-finta.it", "path": "/"}])
    assert client.delete(f"{API}/sources/{src.id}/session", headers=h).status_code == 200
    assert not site_session.has(src.id)
    assert client.post(f"{API}/sources/{src.id}/learn/redo-login", headers=h).status_code == 422  # niente accesso noto
    db.add(sl.SiteLearning(source_id=src.id, profile_id=src.profile_id, status="finita", step="ricetta",
                           login_url="https://ditta-finta.it/accedi"))
    db.commit()
    site_session.save(src.id, [{"name": "sid", "value": SECRET, "domain": "ditta-finta.it", "path": "/"}])
    r = client.post(f"{API}/sources/{src.id}/learn/redo-login", headers=h)
    assert r.status_code == 200 and r.json()["step"] == "accesso" and r.json()["session_saved"] is False
    assert started and not site_session.has(src.id)


def test_no_secret_in_any_response(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                                   started: list[uuid.UUID]) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    site_session.save(src.id, [{"name": "sid", "value": SECRET, "domain": "ditta-finta.it", "path": "/"}])
    row = sl.SiteLearning(source_id=src.id, profile_id=src.profile_id, status="accesso")
    sl.add_event(row, f"errore con password={SECRET} su https://ditta-finta.it/a?sid={SECRET}")
    db.add(row)
    db.commit()
    body: Any = [client.get(f"{API}/sources/{src.id}/learn", headers=h).text,
                 client.get(f"{API}/profiles/{src.profile_id}/learning", headers=h).text]
    assert all(SECRET not in t for t in body) and "session_saved" in body[0]


def test_login_url_given_by_the_user_is_trusted(client: TestClient, normal_user_token_headers: dict[str, str],
                                               db: Session, started: list[uuid.UUID]) -> None:
    src = _source(client, normal_user_token_headers, db)
    r = client.post(f"{API}/sources/{src.id}/learn", json={"login_url": "https://sso.altro-sito.example/accedi"},
                    headers=normal_user_token_headers)
    assert r.status_code == 200 and started
    db.expire_all()
    assert sl.for_source(db, src.id).login_ok is True  # type: ignore[union-attr]


def test_answer_yes_confirms_the_login_page(client: TestClient, normal_user_token_headers: dict[str, str],
                                            db: Session, started: list[uuid.UUID]) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    db.add(sl.SiteLearning(source_id=src.id, profile_id=src.profile_id, status="in_pausa", step="accesso",
                           login_url="https://sso.altro-sito.example/accedi", question="Apro?"))
    db.commit()
    client.post(f"{API}/sources/{src.id}/learn/answer", json={"answer": "si"}, headers=h)
    db.expire_all()
    assert sl.for_source(db, src.id).answer == "si" and started  # type: ignore[union-attr]


RECIPE = {"start_url": "https://ditta-finta.it/lavora", "list_item": "div.job",
          "fields": {"title": {"css": "h2", "attr": "text"}, "url": {"css": "a", "attr": "href"}},
          "login": {"url": "https://ditta-finta.it/accedi"}}


def _preview(db: Session, src: Source) -> None:
    db.add(sl.SiteLearning(source_id=src.id, profile_id=src.profile_id, status="anteprima", step="ricetta",
                           login_url="https://ditta-finta.it/accedi", draft={"preview": [], "recipe": RECIPE}))
    db.commit()
    site_session.save(src.id, [{"name": "sid", "value": SECRET, "domain": "ditta-finta.it", "path": "/"}])


def test_recipe_is_saved_only_when_preview_is_accepted(client: TestClient, normal_user_token_headers: dict[str, str],
                                                       db: Session, started: list[uuid.UUID]) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    _preview(db, src)
    assert db.exec(select(SourceRecipe).where(SourceRecipe.source_id == src.id)).first() is None
    client.post(f"{API}/sources/{src.id}/learn/confirm", json={"accept": True}, headers=h)
    db.expire_all()
    saved = db.exec(select(SourceRecipe).where(SourceRecipe.source_id == src.id)).one()
    assert saved.recipe["login"]["url"] == "https://ditta-finta.it/accedi"
    assert db.get(Source, src.id).kind == "recipe_page" and site_session.has(src.id)  # type: ignore[union-attr]


def test_discarded_preview_leaves_no_recipe_and_no_new_session(client: TestClient,
                                                               normal_user_token_headers: dict[str, str],
                                                               db: Session, started: list[uuid.UUID]) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    _preview(db, src)
    client.post(f"{API}/sources/{src.id}/learn/confirm", json={"accept": False}, headers=h)
    db.expire_all()
    assert db.exec(select(SourceRecipe).where(SourceRecipe.source_id == src.id)).first() is None
    assert db.get(Source, src.id).kind == "portale" and not site_session.has(src.id)  # type: ignore[union-attr]


def test_cancel_forgets_a_new_session(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                                      started: list[uuid.UUID]) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    db.add(sl.SiteLearning(source_id=src.id, profile_id=src.profile_id, status="in_pausa", step="lettura",
                           login_url="https://ditta-finta.it/accedi", question="Confermi?"))
    db.commit()
    site_session.save(src.id, [{"name": "sid", "value": SECRET, "domain": "ditta-finta.it", "path": "/"}])
    assert client.post(f"{API}/sources/{src.id}/learn/answer", json={"answer": "no"}, headers=h).json()["status"] \
        == "annullata"
    assert not site_session.has(src.id)


def test_deleting_source_or_profile_forgets_cookies(client: TestClient, normal_user_token_headers: dict[str, str],
                                                    db: Session, started: list[uuid.UUID]) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    site_session.save(src.id, [{"name": "sid", "value": SECRET, "domain": "ditta-finta.it", "path": "/"}])
    assert client.delete(f"{API}/sources/{src.id}", headers=h).status_code == 200
    assert not site_session.has(src.id)
    src = _source(client, h, db)
    site_session.save(src.id, [{"name": "sid", "value": SECRET, "domain": "ditta-finta.it", "path": "/"}])
    name = db.get(Profile, src.profile_id).name  # type: ignore[union-attr]
    assert client.delete(f"{API}/profiles/{src.profile_id}", params={"confirm": name}, headers=h).status_code == 200
    assert not site_session.has(src.id)


def test_learning_is_registered_in_the_open() -> None:
    from searchjob import models
    from searchjob.api.routes import sources_raw
    from searchjob.jobs import saved_search

    assert hasattr(models, "SiteLearning") and not hasattr(saved_search, "SiteLearning")
    assert not any("learn" in getattr(r, "path", "") for r in sources_raw.router.routes)
    main = (Path(models.__file__).parent / "api" / "main.py").read_text(encoding="utf-8")
    assert "sources_learn" in main
