"""«Impara un sito» (F56), comandi dell'utente: Pausa, Avanti un passo, Rivedi, Correggi a mano, e i due campi nuovi
(scadenza della sessione, CAPTCHA degli ultimi 30 giorni). Il lavoro in background è un registro delle partenze."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.core import audit
from searchjob.core.config import settings
from searchjob.jobs import site_learn_run, site_session
from searchjob.jobs import site_learning as sl
from tests.api.routes.test_sources_learn import _source, started  # noqa: F401 - fixture e creatore di fonti

API = settings.API_V1_STR
RECIPE: dict[str, Any] = {"start_url": "https://ditta-finta.it/lavora", "list_item": "li.job",
                          "fields": {"title": {"css": "a"}, "url": {"css": "a", "attr": "href"}}}


def _row(db: Session, src: Any, **kw: Any) -> sl.SiteLearning:
    row = sl.SiteLearning(source_id=src.id, profile_id=src.profile_id, **kw)
    db.add(row)
    db.commit()
    return row


def _alive(monkeypatch: pytest.MonkeyPatch, value: bool) -> None:
    monkeypatch.setattr(site_learn_run, "running", lambda lid: value)


def test_pause_while_running_asks_the_thread_to_stop(client: TestClient, normal_user_token_headers: dict[str, str],
                                                     db: Session, started: list[uuid.UUID],  # noqa: F811
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    _row(db, src, status="lettura", step="lettura")
    _alive(monkeypatch, True)
    r = client.post(f"{API}/sources/{src.id}/learn/pause", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "lettura"  # lo stato cambia quando il thread si ferma
    db.expire_all()
    assert sl.for_source(db, src.id).answer == "pausa"  # type: ignore[union-attr]


def test_pause_without_thread_pauses_at_once_and_can_resume(client: TestClient,
                                                            normal_user_token_headers: dict[str, str], db: Session,
                                                            started: list[uuid.UUID]) -> None:  # noqa: F811
    h = normal_user_token_headers
    src = _source(client, h, db)
    _row(db, src, status="accesso", question="Accedi")
    r = client.post(f"{API}/sources/{src.id}/learn/pause", headers=h).json()
    assert r["status"] == "in_pausa" and r["question"] is None and r["can_resume"] is True
    assert r["needs_attention"] is False  # una pausa voluta non è una domanda


def test_pause_step_review_refuse_when_not_applicable(client: TestClient, normal_user_token_headers: dict[str, str],
                                                      db: Session, started: list[uuid.UUID],  # noqa: F811
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    h = normal_user_token_headers
    src = _source(client, h, db)
    for path in ("pause", "step", "review"):
        assert client.post(f"{API}/sources/{src.id}/learn/{path}", headers=h).status_code == 404  # niente apprendimento
    row = _row(db, src, status="finita")
    assert client.post(f"{API}/sources/{src.id}/learn/pause", headers=h).status_code == 409
    assert client.post(f"{API}/sources/{src.id}/learn/step", headers=h).status_code == 409
    sl.update(db, row.id, status="in_pausa", step="lettura")
    _alive(monkeypatch, True)
    assert client.post(f"{API}/sources/{src.id}/learn/step", headers=h).status_code == 409  # prima la pausa
    assert client.post(f"{API}/sources/{src.id}/learn/review", headers=h).status_code == 409
    assert started == []


def test_step_runs_one_stage_only(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                                  monkeypatch: pytest.MonkeyPatch) -> None:
    h = normal_user_token_headers
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(site_learn_run, "start", lambda lid, **kw: calls.append(kw) or True)
    _alive(monkeypatch, False)
    src = _source(client, h, db)
    _row(db, src, status="in_pausa", step="lettura")
    r = client.post(f"{API}/sources/{src.id}/learn/step", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "avvio" and calls == [{"one_step": True}]


def test_review_rereads_from_the_start_with_the_saved_session(client: TestClient,
                                                              normal_user_token_headers: dict[str, str],
                                                              db: Session, started: list[uuid.UUID],  # noqa: F811
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    h = normal_user_token_headers
    _alive(monkeypatch, False)
    src = _source(client, h, db)
    _row(db, src, status="anteprima", step="ricetta", draft={"preview": [{"title": "x"}], "recipe": RECIPE},
         login_url="https://ditta-finta.it/accedi", login_ok=True)
    r = client.post(f"{API}/sources/{src.id}/learn/review", headers=h)
    assert r.status_code == 409 and "accesso" in r.json()["detail"].lower()  # niente sessione: prima l'accesso
    site_session.save(src.id, [{"name": "sid", "value": "v" * 12, "domain": "ditta-finta.it", "path": "/"}])
    r = client.post(f"{API}/sources/{src.id}/learn/review", headers=h)
    assert r.status_code == 200 and r.json()["status"] == "avvio" and r.json()["preview"] == []
    assert started and sl.for_source(db, src.id).step == "lettura"  # type: ignore[union-attr]


def test_review_never_reuses_the_old_cost_yes(client: TestClient, normal_user_token_headers: dict[str, str],
                                              db: Session, started: list[uuid.UUID],  # noqa: F811
                                              monkeypatch: pytest.MonkeyPatch) -> None:
    """La rilettura usa l'AI: il «sì» al costo del primo giro non vale, serve un nuovo «sì» dell'utente."""
    h = normal_user_token_headers
    _alive(monkeypatch, False)
    src = _source(client, h, db)
    _row(db, src, status="anteprima", step="ricetta", confirmed=True, draft={"preview": [], "recipe": RECIPE})
    url = f"{API}/sources/{src.id}/learn/review"
    assert client.post(url, headers=h).status_code == 200
    db.expire_all()
    assert sl.for_source(db, src.id).confirmed is False  # type: ignore[union-attr]
    sl.update(db, sl.for_source(db, src.id).id, status="anteprima")  # type: ignore[union-attr]
    assert client.post(url, json={"confirmed": True}, headers=h).status_code == 200
    db.expire_all()
    assert sl.for_source(db, src.id).confirmed is True  # type: ignore[union-attr]


def test_correct_edits_selectors_only_and_never_the_domain(client: TestClient,
                                                           normal_user_token_headers: dict[str, str], db: Session,
                                                           started: list[uuid.UUID],  # noqa: F811
                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    h = normal_user_token_headers
    monkeypatch.setattr(site_learn_run, "learn_recipe", lambda *a, **k: pytest.fail("la correzione non usa l'AI"))
    monkeypatch.setattr(site_learn_run, "rerun_preview", lambda *a, **k: [{"title": "Posto 1", "url": "u"}])
    src = _source(client, h, db)
    _row(db, src, status="anteprima", step="ricetta", draft={"preview": [], "recipe": RECIPE})
    url = f"{API}/sources/{src.id}/learn/correct"
    r = client.post(url, json={"list_item": "div.card", "fields": {"title": {"css": "h2 a"}}}, headers=h)
    assert r.status_code == 200 and r.json()["preview"] == [{"title": "Posto 1", "url": "u"}]
    db.expire_all()
    recipe = sl.for_source(db, src.id).draft["recipe"]  # type: ignore[union-attr]
    assert recipe["list_item"] == "div.card" and recipe["fields"]["title"]["css"] == "h2 a"
    assert recipe["start_url"] == RECIPE["start_url"] and recipe["fields"]["url"]["attr"] == "href"
    assert r.json()["recipe"]["list_item"] == "div.card"  # le istruzioni si rivedono dalla stessa risposta
    assert client.post(url, json={"start_url": "https://altro.example/x"}, headers=h).status_code == 422
    assert client.post(url, json={"list_item": "div > <script>"}, headers=h).status_code == 422
    assert client.post(url, json={}, headers=h).status_code == 422  # niente da correggere


def test_correct_refuses_the_start_url_even_next_to_valid_fields(client: TestClient,
                                                                normal_user_token_headers: dict[str, str],
                                                                db: Session, started: list[uuid.UUID],  # noqa: F811
                                                                monkeypatch: pytest.MonkeyPatch) -> None:
    h = normal_user_token_headers
    monkeypatch.setattr(site_learn_run, "rerun_preview", lambda *a, **k: [])
    src = _source(client, h, db)
    _row(db, src, status="anteprima", step="ricetta", draft={"preview": [], "recipe": RECIPE})
    r = client.post(f"{API}/sources/{src.id}/learn/correct",
                    json={"list_item": "div.card", "start_url": "https://altro.example/x"}, headers=h)
    assert r.status_code == 422


def test_correct_only_on_a_preview(client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
                                   started: list[uuid.UUID]) -> None:  # noqa: F811
    h = normal_user_token_headers
    src = _source(client, h, db)
    url = f"{API}/sources/{src.id}/learn/correct"
    assert client.post(url, json={"list_item": "li"}, headers=h).status_code == 404
    _row(db, src, status="lettura", step="lettura")
    assert client.post(url, json={"list_item": "li"}, headers=h).status_code == 409


def test_correct_login_url_other_domain_asks_with_the_full_address(client: TestClient,
                                                                   normal_user_token_headers: dict[str, str],
                                                                   db: Session, started: list[uuid.UUID],  # noqa: F811
                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    h = normal_user_token_headers
    monkeypatch.setattr(site_learn_run, "rerun_preview", lambda *a, **k: [])
    src = _source(client, h, db)
    _row(db, src, status="anteprima", step="ricetta", draft={"preview": [], "recipe": RECIPE},
         login_url="https://ditta-finta.it/accedi", login_ok=True)
    url = f"{API}/sources/{src.id}/learn/correct"
    other = "https://accesso-altrove.example/entra?x=1"
    r = client.post(url, json={"login_url": other}, headers=h)
    assert r.status_code == 409 and other in r.json()["detail"]  # indirizzo completo, mai abbreviato
    db.expire_all()
    assert sl.for_source(db, src.id).login_url == "https://ditta-finta.it/accedi"  # type: ignore[union-attr]
    same = client.post(url, json={"login_url": "https://www.ditta-finta.it/area"}, headers=h)
    assert same.status_code == 200  # stesso dominio registrabile: senza domande
    ok = client.post(url, json={"login_url": other, "confirm_login": True, "confirm_login_url": other},
                    headers=h)
    assert ok.status_code == 200
    db.expire_all()
    row = sl.for_source(db, src.id)
    assert row.login_url == other and row.login_ok is True  # type: ignore[union-attr]
    assert row.draft["recipe"]["login"]["url"] == other  # type: ignore[index,union-attr]
    assert client.post(url, json={"login_url": "javascript:alert(1)"}, headers=h).status_code == 422


def test_correct_login_confirmation_is_for_the_address_the_user_saw(client: TestClient,
                                                                    normal_user_token_headers: dict[str, str],
                                                                    db: Session, started: list[uuid.UUID],  # noqa: F811
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    h = normal_user_token_headers
    monkeypatch.setattr(site_learn_run, "rerun_preview", lambda *a, **k: [])
    src = _source(client, h, db)
    _row(db, src, status="anteprima", step="ricetta", draft={"preview": [], "recipe": RECIPE},
         login_url="https://ditta-finta.it/accedi", login_ok=True)
    url = f"{API}/sources/{src.id}/learn/correct"
    seen, other = "https://accesso-altrove.example/entra", "https://altro-ancora.example/entra"
    # confermato un indirizzo, mandato un altro: si richiede, mai accettato
    r = client.post(url, json={"login_url": other, "confirm_login": True, "confirm_login_url": seen}, headers=h)
    assert r.status_code == 409 and other in r.json()["detail"]
    r = client.post(url, json={"login_url": other, "confirm_login": True}, headers=h)  # senza l'indirizzo visto
    assert r.status_code == 409
    db.expire_all()
    assert sl.for_source(db, src.id).login_url == "https://ditta-finta.it/accedi"  # type: ignore[union-attr]
    ok = client.post(url, json={"login_url": seen, "confirm_login": True, "confirm_login_url": seen}, headers=h)
    assert ok.status_code == 200


def test_correct_login_on_another_site_must_be_https(client: TestClient, normal_user_token_headers: dict[str, str],
                                                     db: Session, started: list[uuid.UUID],  # noqa: F811
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    h = normal_user_token_headers
    monkeypatch.setattr(site_learn_run, "rerun_preview", lambda *a, **k: [])
    src = _source(client, h, db)
    _row(db, src, status="anteprima", step="ricetta", draft={"preview": [], "recipe": RECIPE},
         login_url="https://ditta-finta.it/accedi", login_ok=True)
    plain = "http://accesso-altrove.example/entra"
    r = client.post(f"{API}/sources/{src.id}/learn/correct",
                    json={"login_url": plain, "confirm_login": True, "confirm_login_url": plain}, headers=h)
    assert r.status_code == 422 and "https" in r.json()["detail"]


def test_new_routes_belong_to_the_owner_only(client: TestClient, normal_user_token_headers: dict[str, str],
                                             superuser_token_headers: dict[str, str], db: Session,
                                             started: list[uuid.UUID]) -> None:  # noqa: F811
    src = _source(client, normal_user_token_headers, db)
    _row(db, src, status="anteprima", draft={"preview": [], "recipe": RECIPE})
    for path, body in (("pause", None), ("step", None), ("review", None), ("correct", {"list_item": "li"})):
        r = client.post(f"{API}/sources/{src.id}/learn/{path}", json=body, headers=superuser_token_headers)
        assert r.status_code == 404, path


def test_session_expiry_is_the_first_cookie_to_expire(client: TestClient, normal_user_token_headers: dict[str, str],
                                                      db: Session, started: list[uuid.UUID]) -> None:  # noqa: F811
    h = normal_user_token_headers
    src = _source(client, h, db)
    _row(db, src, status="finita")
    url = f"{API}/sources/{src.id}/learn"
    assert client.get(url, headers=h).json()["session_expires"] is None  # niente sessione
    soon, later = datetime(2027, 1, 5, 10, 0, tzinfo=UTC), datetime(2027, 3, 1, tzinfo=UTC)
    cookie: dict[str, Any] = {"domain": "ditta-finta.it", "path": "/", "value": "valore-finto-0123"}
    site_session.save(src.id, [{**cookie, "name": "a", "expires": later.timestamp()},
                               {**cookie, "name": "b", "expires": soon.timestamp()},
                               {**cookie, "name": "c", "expires": -1}])  # -1: cookie di sessione, non scade da solo
    body = client.get(url, headers=h).json()
    assert body["session_saved"] is True and datetime.fromisoformat(body["session_expires"]) == soon
    site_session.save(src.id, [{**cookie, "name": "c", "expires": -1}])
    assert client.get(url, headers=h).json()["session_expires"] is None  # «finché non chiudi la sessione»


def test_captchas_of_the_last_30_days_come_from_the_register(client: TestClient,
                                                             normal_user_token_headers: dict[str, str],
                                                             db: Session, started: list[uuid.UUID]) -> None:  # noqa: F811
    h = normal_user_token_headers
    src = _source(client, h, db)
    _row(db, src, status="finita")
    url = f"{API}/sources/{src.id}/learn"
    assert client.get(url, headers=h).json()["captchas_30d"] == 0  # registro vuoto: zero, mai un errore
    now = datetime.now(UTC)
    for days, who in ((1, str(src.id)), (29, str(src.id)), (31, str(src.id)), (2, str(uuid.uuid4()))):
        db.add(audit.Audit(who="impara-sito", what="captcha_sito", to=who, at=now - timedelta(days=days)))
    db.add(audit.Audit(who="impara-sito", what="altro", to=str(src.id), at=now))
    db.commit()
    assert client.get(url, headers=h).json()["captchas_30d"] == 2  # solo questa fonte, 30 giorni, solo CAPTCHA
    assert client.get(f"{API}/profiles/{src.profile_id}/learning", headers=h).json()[0]["captchas_30d"] == 2


def test_a_captcha_met_while_waiting_is_written_in_the_register(db: Session) -> None:
    from searchjob.core.db import engine

    sid = uuid.uuid4()
    assert sl.captchas_last_30_days(db, sid) == 0
    site_learn_run.register_captcha(sid)
    with Session(engine) as s:
        assert sl.captchas_last_30_days(s, sid) == 1


def test_a_question_waiting_shows_in_the_notices_todo_list_and_vanishes_when_answered(
        client: TestClient, normal_user_token_headers: dict[str, str], db: Session,
        started: list[uuid.UUID]) -> None:  # noqa: F811
    """R10a (voce 20): la campanella dice che «Impara un sito» aspetta una risposta; risposta data, la voce sparisce."""
    from searchjob.dashboard.avvisi import avvisi
    from searchjob.profiles.models import Profile

    h = normal_user_token_headers
    src = _source(client, h, db)
    profile = db.get(Profile, src.profile_id)
    assert profile is not None
    assert [a for a in avvisi(db, profile, admin=False).da_fare if a.kind == "impara_sito"] == []  # niente da dire: niente voce
    row = _row(db, src, status="in_pausa", step="accesso", question="Che indirizzo ha la pagina di accesso?")
    out = [a for a in avvisi(db, profile, admin=False).da_fare if a.kind == "impara_sito"]
    assert len(out) == 1 and "domanda" in out[0].title and out[0].link == "/annunci?scheda=fonti"
    assert out[0].group == "Fonti e chiavi"
    row.status, row.question = "finita", None
    db.add(row)
    db.commit()
    assert [a for a in avvisi(db, profile, admin=False).da_fare if a.kind == "impara_sito"] == []
