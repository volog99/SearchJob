"""«Indaga» manda all'AI solo le righe del registro che riguardano l'azione (analisi S11)."""

import json
import re
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from searchjob.actions import investigate, service
from searchjob.core import logs
from searchjob.core.config import settings
from searchjob.models import User

API = settings.API_V1_STR

LOG = """\
2026-11-11 10:00:01 INFO POST /api/v1/applications/abc/apply 500
Traceback (most recent call last):
  File "quick_apply.py", line 10, in apply
RuntimeError: invio non riuscito
2026-11-11 10:00:02 ERROR documento Carta_Giada_Verdoni.pdf non leggibile
2026-11-11 10:00:03 INFO GET /api/v1/profiles/xyz 200
Traceback (most recent call last):
  File "altro.py", line 3, in altro
ValueError: riga di un altro utente
"""


def test_admin_sees_old_lines_of_the_action(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Registro di prima, senza utente: l'amministratore vede le righe dell'azione con il loro traceback."""
    path = tmp_path / "server.log"
    path.write_text(LOG, encoding="utf-8")
    monkeypatch.setattr(logs, "LOG_PATH", path)
    lines = investigate._log_lines("POST /api/v1/applications/{application_id}/apply", superuser=True)
    text = "\n".join(lines)
    assert "quick_apply.py" in text and "/api/v1/applications/abc/apply" in text
    assert "Giada" not in text and "altro utente" not in text
    assert investigate._log_lines("POST /api/v1/applications/{application_id}/apply") == []  # utente normale


APPLY = "/api/v1/applications/{}/apply"
SHARED = """\
2026-12-05 10:00:01 ERROR searchjob: POST /api/v1/applications/1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed/apply 500 \
marcatore_a
Traceback (most recent call last):
  File "quick_apply.py", line 10, in apply
RuntimeError: invio non riuscito marcatore_b
"""


def _write_real_log(path: Path, entries: list[tuple[User | None, str | None, str, bool]]) -> None:
    """Righe scritte dal registro vero (`core.logs`): ogni voce nel contesto della sua richiesta, come le scrive il
    server; utente vuoto = lavoro in background."""
    import contextvars
    import logging

    from searchjob.core.actor import set_actor

    def emit(user: User | None, request: str | None, text: str, with_traceback: bool) -> None:
        set_actor(user.id if user else None, request)
        if not with_traceback:
            logging.getLogger("searchjob.prova").warning(text)
            return
        try:  # «file:<percorso>»: un FileNotFoundError vero, con il percorso come lo scrive Python
            open(text[5:]) if text.startswith("file:") else None  # noqa: SIM115
            raise RuntimeError(text)
        except (RuntimeError, FileNotFoundError):
            logging.getLogger("uvicorn.error").exception("Exception in ASGI application")

    logs.setup_server_log()
    try:
        for entry in entries:
            contextvars.copy_context().run(emit, *entry)
    finally:
        logs.close_server_log()
    assert path.is_file()


def test_normal_user_gets_only_own_lines_of_that_request(db: Session, tmp_path: Path,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "server.log"
    monkeypatch.setattr(logs, "LOG_PATH", path)
    a, b = _two_users(db)
    a_id, b_id = "6ec0bd7f-11c0-43da-975e-2a8ad9ebae0b", "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed"
    _write_real_log(path, [
        (a, "POST " + APPLY.format(a_id), "riga di A prima", False),
        (b, "POST " + APPLY.format(b_id), "candidatura rifiutata", True),
        (None, None, "Operazione /applications non riuscita marcatore_bg", False),  # lavoro in background
        (a, "GET /api/v1/profiles/xyz", "altra richiesta marcatore_altra", False),
        (a, "POST " + APPLY.format(a_id), "smtp 535 rifiutato", True),
        (b, "POST " + APPLY.format(b_id), "secondo errore marcatore_b", False),
    ])
    row = service.record(db, user_id=a.id, profile_id=None, method="POST", path=APPLY.format(a_id), status=500,
                         message="invio non riuscito")
    lines = investigate._log_lines(row.endpoint, user_id=a.id)
    text = "\n".join(lines)
    assert "riga di A prima" in text and "Traceback" in text  # il traceback della propria voce resta
    assert text.count("Exception in ASGI application") == 1  # quello di B no
    assert "marcatore_b" not in text and "marcatore_bg" not in text and "marcatore_altra" not in text
    assert str(a.id) not in text and a_id not in text and "[u=" not in text  # all'AI niente id né etichette
    dump = _sent(db, monkeypatch, a, row.id)  # ciò che riceve il provider finto
    assert "riga di A prima" in dump and "marcatore_b" not in dump and str(b.id) not in dump
    admin = "\n".join(investigate._log_lines(row.endpoint, user_id=a.id, superuser=True))
    assert "marcatore_b" in admin and "marcatore_bg" in admin  # l'amministratore vede tutto
    assert admin.count("Exception in ASGI application") == 2


def test_api_investigate_as_normal_user_or_admin(db: Session, client: TestClient, tmp_path: Path,
                                                 monkeypatch: pytest.MonkeyPatch,
                                                 normal_user_token_headers: dict[str, str],
                                                 superuser_token_headers: dict[str, str]) -> None:
    """Dalla rotta: l'utente normale non riceve le righe di un altro sulla stessa operazione, l'amministratore sì."""
    path = tmp_path / "server.log"
    monkeypatch.setattr(logs, "LOG_PATH", path)
    other, _ = _two_users(db)
    _write_real_log(path, [(other, "POST /api/v1/cv", "errore marcatore_altro", False)])
    sent: list[dict[str, object]] = []
    monkeypatch.setattr(investigate, "run_role", lambda _r, payload, **_: sent.append(payload) or {
        "causa": "c", "soluzione": "s", "fonti": []})
    for headers in (normal_user_token_headers, superuser_token_headers):
        row = client.post(f"{API}/actions/log", headers=headers,
                          json={"method": "POST", "path": "/api/v1/cv", "status": 500, "message": "guasto"}).json()
        assert client.post(f"{API}/actions/{row['id']}/investigate", headers=headers).status_code == 200
    assert "marcatore_altro" not in json.dumps(sent[0]) and "marcatore_altro" in json.dumps(sent[1])


def test_traceback_cut_at_the_top_belongs_to_no_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Le 300 righe lette possono cominciare a metà di un traceback: quelle righe non sono di nessuno."""
    user = uuid.uuid4()
    path = tmp_path / "server.log"
    path.write_text(
        '  File "altro.py", line 3, in altro\n    dato marcatore_orfano\n'
        f"2026-12-05 10:00:01 WARNING searchjob: [u={user} POST /api/v1/cv] mia riga\n"
        "seconda riga del mio messaggio\n"
        f"2026-12-05 10:00:02 WARNING searchjob: [u=- -] [u={user} POST /api/v1/cv] marcatore_finto\n",
        encoding="utf-8")
    monkeypatch.setattr(logs, "LOG_PATH", path)
    text = "\n".join(investigate._log_lines("POST /cv", user_id=user))
    assert "mia riga" in text and "seconda riga del mio messaggio" in text
    # né il pezzo senza data in cima né un'etichetta scritta dentro il messaggio
    assert "marcatore_orfano" not in text and "marcatore_finto" not in text


def _two_users(db: Session) -> tuple[User, User]:
    from tests.utils.user import create_random_user

    return create_random_user(db), create_random_user(db)


def _sent(db: Session, monkeypatch: pytest.MonkeyPatch, user: User, row_id: object, **kw: object) -> str:
    sent: list[dict[str, object]] = []
    monkeypatch.setattr(investigate, "run_role", lambda _r, payload, **_: sent.append(payload) or {"fonti": []})
    monkeypatch.setattr(investigate, "get_backend", lambda: None)  # nessuna ricerca vera
    investigate.investigate(db, user.id, row_id, **kw)  # type: ignore[arg-type]
    return json.dumps(sent, ensure_ascii=False)


def test_shared_log_without_user_never_reaches_a_normal_user(db: Session, tmp_path: Path,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    """Righe del registro senza l'utente (formato di prima, lavori in background): a un utente normale non vanno,
    perché possono essere di un altro utente sullo stesso percorso."""
    path = tmp_path / "server.log"
    path.write_text(SHARED, encoding="utf-8")
    monkeypatch.setattr(logs, "LOG_PATH", path)
    a, _b = _two_users(db)  # nessun profilo: il profilo vuoto non rompe nulla
    row = service.record(db, user_id=a.id, profile_id=None, method="POST", path=APPLY.format(uuid.uuid4()),
                         status=500, message="invio non riuscito")
    dump = _sent(db, monkeypatch, a, row.id)
    assert "invio non riuscito" in dump  # la propria richiesta sì
    assert "marcatore_b" not in dump and "quick_apply" not in dump


TECH = ("smtp 535 rifiutato da smtp.finto.it per giada.verdoni@esempio.it "
        "https://utente-finto:pw-finta-77@api.finta.it/v1/send?token=tok-finto-123 api_key=sk-finta1234567890abc")


def test_investigator_gets_the_technical_line_without_secrets(db: Session, tmp_path: Path,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    """L'ultima riga del traceback («RuntimeError: smtp 535 …») arriva al provider com'è, senza email, credenziali
    negli indirizzi, chiavi e cartella dell'utente; quella di B no. All'utente non torna il nome dell'eccezione."""
    from sqlmodel import delete

    from searchjob.ai import runner
    from searchjob.ai.models import ProviderConnection
    from searchjob.profiles.models import Profile
    from tests.fakes.fake_provider import FakeProvider

    path = tmp_path / "server.log"
    monkeypatch.setattr(logs, "LOG_PATH", path)
    a, b = _two_users(db)
    a_id, b_id = "6ec0bd7f-11c0-43da-975e-2a8ad9ebae0b", "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed"
    missing = Path.home() / "Documenti_finti" / "cv_marcatore.pdf"
    _write_real_log(path, [(a, "POST " + APPLY.format(a_id), TECH, True),
                           (b, "POST " + APPLY.format(b_id), "smtp 550 marcatore_b", True),
                           (a, "POST " + APPLY.format(a_id), f"file:{missing}", True)])
    profile = Profile(owner_id=a.id, name="Giada", sheet={"basics": {"name": "Giada Verdoni"}})
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.add_all([profile, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    row = service.record(db, user_id=a.id, profile_id=profile.id, method="POST", path=APPLY.format(a_id),
                         status=500, message="invio non riuscito")
    answer = {"causa": "Il server ha risposto RuntimeError: smtp 535 (SMTPAuthenticationError)",
              "soluzione": "Un ConnectError di rete: riprova.", "azione": None, "fonti": []}
    fake = FakeProvider([json.dumps(answer)])
    monkeypatch.setattr(runner, "provider_factory", lambda _conn: fake)
    monkeypatch.setattr(investigate, "get_backend", lambda: None)  # nessuna ricerca vera
    out = investigate.investigate(db, a.id, row.id)
    sent = fake.sent_text()
    assert "RuntimeError: smtp 535 rifiutato da smtp.finto.it" in sent  # il testo tecnico arriva
    for secret in ("giada.verdoni", "Verdoni", "utente-finto", "pw-finta-77", "tok-finto-123", "sk-finta",
                   "marcatore_b"):
        assert secret not in sent, secret
    # il percorso del FileNotFoundError (su Windows con le barre raddoppiate) arriva senza la cartella dell'utente
    assert "FileNotFoundError" in sent and "Documenti_finti" in sent
    assert not re.search(re.escape(Path.home().name) + r"[\\/]+Documenti_finti", sent, re.I)
    assert "RuntimeError" not in out["causa"] and "SMTPAuthenticationError" not in out["causa"]
    assert "535" in out["causa"] and "ConnectError" not in out["soluzione"]


def test_no_log_file_no_lines(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(logs, "LOG_PATH", tmp_path / "manca.log")
    assert investigate._log_lines("POST /api/v1/applications/{application_id}/apply") == []
