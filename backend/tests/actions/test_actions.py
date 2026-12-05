"""Controllo di ogni azione (spec Fase 9 §M): registro, esiti mancati dei task, avviso e indagine dell'Assistente."""

import json
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.actions import investigate, service
from searchjob.actions.models import ActionLog
from searchjob.agent_errors.models import AgentError
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.jobs.websearch import WebResult
from searchjob.models import User

API = settings.API_V1_STR


def _user(db: Session) -> User:
    return db.exec(select(User)).first()  # type: ignore[return-value]


def test_labels_are_italian() -> None:
    assert service.label_for("POST", "/api/v1/profiles/abc/search") == "Avvia ricerca"
    assert service.label_for("POST", "/api/v1/catalog/connettori/gmail/verify") == "Verifica di un collegamento"
    assert service.label_for("PATCH", "/api/v1/sconosciuto/123") == "Modifica"


def test_log_api_records_and_lists_failures(client: TestClient, superuser_token_headers: dict[str, str],
                                            normal_user_token_headers: dict[str, str]) -> None:
    # solo gli errori di questo test: altri file nello stesso processo (pytest -n) ne registrano poco prima
    since = datetime.now(UTC).isoformat()
    h = superuser_token_headers
    ok = client.post(f"{API}/actions/log", json={"method": "POST", "path": "/api/v1/profiles/x/search",
                                                  "status": 200}, headers=h).json()
    assert ok["outcome"] == "ok"
    bad = client.post(f"{API}/actions/log", json={
        "method": "POST", "path": "/api/v1/catalog/connettori/gmail/verify", "status": 422,
        "message": "Accesso rifiutato per mario.finto@gmail.com con password Segreta123"}, headers=h).json()
    assert bad["outcome"] == "errore" and bad["action"] == "Verifica di un collegamento"
    assert "mario.finto@gmail.com" not in bad["message"]  # niente dati personali nel registro
    failures = client.get(f"{API}/actions/failures", params={"after": since}, headers=h).json()
    assert [f["id"] for f in failures] == [bad["id"]]
    assert client.get(f"{API}/actions/failures", params={"after": since}, headers=normal_user_token_headers).json() == []


def test_log_after_profile_deleted_keeps_the_action(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    # Il frontend registra «Eliminazione in profilo» con l'id appena cancellato: prima era un 500 (chiave esterna).
    gone = str(uuid.uuid4())
    row = client.post(f"{API}/actions/log", json={"method": "DELETE", "path": f"/api/v1/profiles/{gone}",
                                                   "status": 200, "profile_id": gone}, headers=superuser_token_headers)
    assert row.status_code == 200
    assert row.json()["profile_id"] is None


def test_failed_task_becomes_missed_outcome(db: Session) -> None:
    user = _user(db)

    def boom(_payload: dict) -> dict:
        raise RuntimeError("fonte rotta")

    tasks.register("prova.rotta", boom)
    task = tasks.submit("prova.rotta", {"user_id": str(user.id)})
    tasks._execute(task.id)
    row = db.exec(select(ActionLog).where(ActionLog.task_id == task.id)).first()
    assert row is not None and row.outcome == "esito_mancato" and "fonte rotta" in row.message
    err = db.exec(select(AgentError).where(AgentError.kind == "azione_fallita")).first()
    assert err is not None and err.role == "app"


def test_expect_search_without_sources_is_a_missed_outcome(db: Session) -> None:
    user = _user(db)
    assert service.expect_search(db, user_id=user.id, profile_id=None, collected=0, errors=["Indeed in errore"]) \
        is not None
    assert service.expect_search(db, user_id=user.id, profile_id=None, collected=12, errors=[]) is None


def test_investigation_uses_only_technical_context_and_web(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    user = _user(db)
    row = service.record(db, user_id=user.id, profile_id=None, method="POST",
                         path="/api/v1/catalog/connettori/gmail/verify", status=422,
                         message="535 5.7.8 Username and Password not accepted per mario.finto@gmail.com")
    sent: list[dict] = []
    queries: list[str] = []

    class Backend:
        def search(self, query: str, max_results: int = 10) -> list[WebResult]:
            queries.append(query)
            return [WebResult(url="https://support.google.com/mail/answer/185833", title="Password per le app",
                              snippet="Usa una password per le app")]

    monkeypatch.setattr(investigate, "get_backend", lambda: Backend())

    def fake_role(role: str, payload: dict, **_: object) -> dict:
        sent.append({"role": role, **payload})
        return {"causa": "Gmail rifiuta la password normale.", "soluzione": "Crea una password per le app.",
                "azione": "apri_collegamenti", "fonti": [{"titolo": "Password per le app",
                                                          "url": "https://support.google.com/mail/answer/185833"}]}

    monkeypatch.setattr(investigate, "run_role", fake_role)
    out = investigate.investigate(db, user.id, row.id)
    assert out["causa"].startswith("Gmail") and out["azione"] == "apri_collegamenti"
    dump = json.dumps(sent, ensure_ascii=False)
    assert sent[0]["role"] == "indagatore" and "mario.finto@gmail.com" not in dump
    assert queries and "mario" not in queries[0] and "535" in queries[0]  # solo il messaggio tecnico
    again = investigate.investigate(db, user.id, row.id)
    assert again == out and len(sent) == 1  # salvata: non si paga due volte
    with pytest.raises(LookupError):
        investigate.investigate(db, uuid.uuid4(), row.id)  # di un altro utente


def test_investigation_sees_the_technical_line_of_a_failed_task(db: Session, tmp_path: Any, monkeypatch: Any) -> None:
    """La riga del log di un task finito male nomina «/<tipo>»: è ciò che «Indaga» cerca, col testo tecnico."""
    import logging

    from searchjob.actions import investigate as inv
    from searchjob.core import logs, tasks

    def boom(_p: dict[str, Any]) -> dict[str, Any]:
        raise KeyError("smtp.finto.it ha risposto 535 https://api.finta.it/x?app_key=CHIAVE-FINTA")

    path = tmp_path / "log.txt"
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.getLogger("searchjob").addHandler(handler)
    try:
        tasks.register("t.indaga", boom)
        tasks.submit("t.indaga", {})
        tasks.run_pending(ignore_schedule=True)
    finally:
        logging.getLogger("searchjob").removeHandler(handler)
        handler.close()
    monkeypatch.setattr(logs, "LOG_PATH", path)
    row = db.exec(select(ActionLog).where(ActionLog.endpoint == "TASK /t.indaga")).one()
    lines = inv._log_lines(row.endpoint, row.task_id)
    assert any("535" in x for x in lines)
    assert "CHIAVE-FINTA" not in path.read_text(encoding="utf-8")
    technical = inv._technical(lines)
    assert "535" in technical and inv.EXTERNAL.search(technical)
    assert inv._technical(["2026-12-05 10:00:00,452 ERROR altro"]) == ""
    assert inv._log_lines(row.endpoint, None) == []  # senza id non si sa di chi sono le righe


def test_investigation_of_a_task_never_takes_another_users_lines(db: Session, tmp_path: Any, monkeypatch: Any) -> None:
    """Due utenti, lo stesso tipo di lavoro: all'AI vanno solo le righe del proprio, e alla ricerca web nessun
    testo libero (può avere nomi che nessun riconoscitore vede)."""
    import logging

    from searchjob.actions import investigate as inv
    from searchjob.core import logs, tasks
    from searchjob.profiles.models import Profile
    from tests.utils.user import create_random_user

    def boom(p: dict[str, Any]) -> dict[str, Any]:
        raise ConnectionError(f"smtp 535 rifiutato per il CV di {p['chi']}")

    path = tmp_path / "log.txt"
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.getLogger("searchjob").addHandler(handler)
    people = {}
    try:
        tasks.register("t.due", boom)
        for name in ("Marco Bianchi", "Lucia Verdi"):
            user = create_random_user(db)
            profile = Profile(owner_id=user.id, name=name)
            db.add(profile)
            db.commit()
            task = tasks.submit("t.due", {"chi": name, "user_id": str(user.id), "profile_id": str(profile.id)})
            people[name] = (user.id, task.id)
        tasks.run_pending(ignore_schedule=True)
    finally:
        logging.getLogger("searchjob").removeHandler(handler)
        handler.close()
    monkeypatch.setattr(logs, "LOG_PATH", path)
    sent: list[dict[str, Any]] = []
    queries: list[str] = []

    class Backend:
        def search(self, query: str, max_results: int = 10) -> list[WebResult]:
            queries.append(query)
            return []

    monkeypatch.setattr(inv, "get_backend", lambda: Backend())
    monkeypatch.setattr(inv, "run_role", lambda role, payload, **_: sent.append(payload) or {"fonti": []})
    user_id, task_id = people["Marco Bianchi"]
    row = db.exec(select(ActionLog).where(ActionLog.task_id == task_id)).one()
    inv.investigate(db, user_id, row.id)
    dump = json.dumps(sent, ensure_ascii=False)
    assert "535" in dump and "Verdi" not in dump and "Lucia" not in dump
    assert "Bianchi" not in dump and "Marco" not in dump  # il proprio nome: mascherato con il profilo
    assert queries == ["ConnectionError smtp 535 errore soluzione"]
