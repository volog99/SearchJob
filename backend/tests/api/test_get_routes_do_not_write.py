"""Regole 68 e 110, versione dinamica: si chiamano tutte le GET dell'app, con dati veri dietro ogni id, e si contano
le scritture SQL, comprese quelle fatte dai servizi che la rotta chiama (il controllo AST di
`test_error_rules_code.py` guarda solo il codice della rotta). Due giri: appena installata (utente unico, nessuna
riga delle impostazioni) e con più utenti. Ogni GET deve arrivare a 2xx, salvo le eccezioni motivate qui sotto."""

import io
import json
import re
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import event
from sqlmodel import Session, delete, select

from searchjob import collaudo
from searchjob.actions.models import ActionLog
from searchjob.ai import configs
from searchjob.ai.models import RoleConfig
from searchjob.api.routes import collaudo as collaudo_route
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.profile_letter import ProfileLetter
from searchjob.assistant.devmode.models import DevChange
from searchjob.assistant.models import Conversation
from searchjob.collaudo import store as collaudo_store
from searchjob.commute import routing
from searchjob.commute.models import RouteCache
from searchjob.contacts.models import Contact
from searchjob.core.config import settings
from searchjob.core.db import engine
from searchjob.core.files import save_file
from searchjob.core.tasks import Task
from searchjob.cv import render
from searchjob.documents.models import Document
from searchjob.insights.models import Experiment
from searchjob.jobs import rawdata
from searchjob.jobs.models import Job, Source
from searchjob.jobs.site_learning import SiteLearning
from searchjob.main import app
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings
from tests.collaudo.fakes import ITEMS, MISSIONS, write_items, write_missions
from tests.utils.docs import make_pdf

API = settings.API_V1_STR
WRITE = re.compile(r"^\s*(INSERT|UPDATE|DELETE|REPLACE)\b", re.IGNORECASE)
# GET che in un giro non possono arrivare a 2xx: (stato atteso, perché)
# la lettura animata mostra pagine di PDF e foto: per queste due rotte l'id è quello di un PDF di prova (`pdf_id`)
# e devono arrivare a 2xx
PAGE_ROUTES = {"/documents/{document_id}/reading", "/documents/{document_id}/page-image"}
SINGLE_USER_ONLY = {
    "/users/": (404, "rotta degli account: esiste solo con più utenti (provata nell'altro giro)"),
    "/users/{user_id}": (404, "rotta degli account: esiste solo con più utenti (provata nell'altro giro)"),
    "/dev-changes/{change_id}": (409, "modalità sviluppatore spenta di serie (provata nell'altro giro)"),
}


@contextmanager
def _sql_writes() -> Iterator[list[str]]:
    found: list[str] = []

    def record(_conn: Any, _cursor: Any, statement: str, *_: Any) -> None:
        if WRITE.match(statement):
            found.append(" ".join(statement.split()[:3]))

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield found
    finally:
        event.remove(engine, "before_cursor_execute", record)


def _reset(multi_user: bool) -> None:
    """Toglie ciò che una GET potrebbe creare «alla prima lettura»."""
    with Session(engine) as session:
        for table in (AppSettings, RoleConfig, Experiment, RouteCache):
            session.exec(delete(table))  # type: ignore[call-overload]
        if multi_user:
            session.add(AppSettings(id=1, multi_user=True, dev_mode=True))
        session.commit()


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(out, "PNG")
    return out.getvalue()


def _seed(db: Session, profile_id: uuid.UUID) -> dict[str, str]:
    """Un oggetto vero (dati finti) per ogni id che compare nei percorsi."""
    user = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = db.get(Profile, profile_id)
    assert profile is not None
    profile.preferences = {"zone": "Milano", "commute_mode": "auto"}
    db.add(profile)
    tag = uuid.uuid4().hex
    job = Job(profile_id=profile_id, status="pronto",
              data={"title": "Magazziniere", "company": "Ditta Finta", "comune": "Bergamo", "salary_min": 27000,
                    "expires_at": "2099-01-31"})
    source = Source(profile_id=profile_id, kind="sito")
    db.add_all([job, source])
    db.commit()
    db.add(SiteLearning(source_id=source.id, profile_id=profile_id))  # «Impara un sito»: lo stato si legge senza scrivere
    db.commit()
    sent_cv = save_file(f"prova-get/{tag}/cv-inviato.pdf", make_pdf(["CV inviato di prova"]), encrypted=False)
    application = Application(profile_id=profile_id, job_id=job.id, status="offerta", interview_at=datetime.now(UTC),
                              cv_snapshot=sent_cv)  # R10a: «Apri il CV inviato» legge senza scrivere
    contact = Contact(profile_id=profile_id, name="Persona Finta", email=f"{tag}@example.com")
    db.add_all([application, contact])
    db.commit()
    shot = save_file(f"prova-get/{tag}/schermata.png", _png(), encrypted=False)
    text = save_file(f"prova-get/{tag}/nota.txt", b"testo finto", encrypted=False)
    group = uuid.uuid4()
    document = Document(profile_id=profile_id, original_name="nota.txt", sha256=tag, storage_path=text, mime="text/plain",
                        encrypted=False)
    pdf_path = save_file(f"prova-get/{tag}/pagina.pdf", make_pdf(["Attestato di prova", "della durata di 4 ore"]),
                         encrypted=False)
    pdf = Document(profile_id=profile_id, original_name="pagina.pdf", sha256=f"{tag}-pdf", storage_path=pdf_path,
                   mime="application/pdf", encrypted=False)
    sides = [Document(profile_id=profile_id, original_name=f"{side}.png", sha256=f"{tag}-{side}", storage_path=shot, mime="image/png",
                      encrypted=False, side=side, group_id=group) for side in ("fronte", "retro")]
    event_row = ApplicationEvent(application_id=application.id, kind="prova", screenshot=shot)
    conversation = Conversation(profile_id=profile_id)
    letter = ProfileLetter(profile_id=profile_id, text="Lettera finta")
    log = ActionLog(user_id=user.id, action="Prova", endpoint="POST /prova", outcome="ok")
    task = Task(kind="prova", status="done")
    change = DevChange(requested_by=user.id, task="prova", status="scartata")
    rows = [document, pdf, *sides, event_row, conversation, letter, log, task, change]
    db.add_all(rows)
    db.commit()
    raw = rawdata.folder(source.id)
    raw.mkdir(parents=True, exist_ok=True)
    (raw / rawdata.FILE_NAME).write_text(json.dumps({"format": rawdata.FORMAT}), encoding="utf-8")
    return {"profile_id": str(profile_id), "job_id": str(job.id), "source_id": str(source.id),
            "application_id": str(application.id), "contact_id": str(contact.id), "document_id": str(document.id), "pdf_id": str(pdf.id),
            "group_id": str(group), "event_id": str(event_row.id), "conversation_id": str(conversation.id),
            "letter_id": str(letter.id), "log_id": str(log.id), "task_id": str(task.id),
            "change_id": str(change.id), "user_id": str(user.id), "tipo": "comuni"}


def _seed_collaudo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Registro del collaudo in una cartella temporanea (mai `data/` del repo) con un giro, uno screenshot e una prova
    con le righe del Monitor; il flusso finisce subito."""
    monkeypatch.setattr(settings, "COLLAUDO_DIR", str(tmp_path / "registro"))
    monkeypatch.setattr(settings, "COLLAUDO_COLONNA", "capo")
    monkeypatch.setattr(collaudo_store, "DOCS_DIR", tmp_path / "voci")
    monkeypatch.setattr(collaudo_route, "STREAM_SECONDS", 0.1)
    write_items(tmp_path / "voci", ITEMS)
    write_missions(tmp_path / "voci", MISSIONS)  # `/missioni` passa dal percorso vero (regola 776)
    r = collaudo.open_round(None)
    name = collaudo.save_shot(r, "AVV-01", _png())
    attempt = collaudo.record("capo", collaudo.AttemptIn(voce="AVV-01", esito="ok", screenshot=[name]))
    return {"giro": str(r.numero), "voce": "AVV-01", "nome": name, "prova": str(attempt.prova)}


def _fake_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Il server dei percorsi risponde (finto): senza, il tragitto sarebbe una stima e non si salverebbe nulla.
    Il PDF della lettera non apre Chromium."""
    answer = {"routes": [{"distance": 50_000, "duration": 2400}]}
    monkeypatch.setattr(settings, "ROUTING_ENABLED", True)
    monkeypatch.setattr(routing, "sleep", lambda _s: None)
    monkeypatch.setattr(routing, "make_client", lambda: httpx.Client(
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json=answer))))
    monkeypatch.setattr(render, "html_to_pdf", lambda _html: b"%PDF-1.4 finto")


@pytest.mark.parametrize("multi_user", [False, True], ids=["utente-unico", "piu-utenti"])
def test_no_get_route_writes_to_the_database(
    client: TestClient, superuser_token_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch, multi_user: bool, tmp_path: Path,
) -> None:
    _fake_network(monkeypatch)
    collaudo_ids = _seed_collaudo(tmp_path, monkeypatch)
    created = client.post(f"{API}/profiles", headers=superuser_token_headers,
                          json={"name": f"Prova {uuid.uuid4()}"})  # database condiviso
    assert created.status_code in (200, 201), created.text
    with Session(engine) as own:  # un errore nei dati non lascia a metà la sessione condivisa
        ids = _seed(own, uuid.UUID(created.json()["id"])) | collaudo_ids
    query = {"profile_id": ids["profile_id"], "role": "assistente", "ids": ids["application_id"]}
    paths = [path for path, ops in app.openapi()["paths"].items() if "get" in ops]
    assert len(paths) >= 50, "il controllo non trova più le rotte GET"
    exceptions = {} if multi_user else SINGLE_USER_ONLY
    written: dict[str, list[str]] = {}
    failed: dict[str, int] = {}
    for path in paths:
        known = {**ids, "document_id": ids["pdf_id"]} if path.removeprefix(API) in PAGE_ROUTES else ids
        url = re.sub(r"\{([^}]+)\}", lambda m, known=known: known.get(m[1], str(uuid.uuid4())), path)
        _reset(multi_user)
        with _sql_writes() as found:
            status = client.get(url, headers=superuser_token_headers, params=query).status_code
        if found:
            written[path] = sorted(set(found))
        short = path.removeprefix(API)
        expected = exceptions.get(short, (None, ""))[0]
        if status != expected and not (expected is None and 200 <= status < 300):
            failed[short] = status
    assert written == {}, f"rotte GET che scrivono (regole 68 e 110): {written}"
    assert failed == {}, f"GET non arrivate in fondo: servono i dati o un'eccezione motivata: {failed}"


def test_the_unsaved_recommended_config_can_be_activated(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    """L'elenco non salva «Consigliata»: l'id mostrato deve valere lo stesso per attivarla."""
    _reset(multi_user=True)
    url = f"{API}/ai/configs"
    with _sql_writes() as found:
        [shown] = client.get(url, headers=superuser_token_headers).json()
    assert found == []
    done = client.post(f"{url}/{shown['id']}/activate", headers=superuser_token_headers)
    assert done.status_code == 200, done.text
    with _sql_writes() as found:
        [saved] = client.get(url, headers=superuser_token_headers).json()
    assert found == []
    assert (saved["id"], saved["active"], saved["builtin"]) == (shown["id"], True, True)


def test_two_requests_saving_the_recommended_config_do_not_fail(monkeypatch: pytest.MonkeyPatch) -> None:
    """Id fisso: se un'altra richiesta la salva tra il controllo e il commit, niente 500."""
    _reset(multi_user=True)
    original = configs._builtin
    with Session(engine) as session:
        owner = session.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one().id

        def raced(own: Session, owner_id: uuid.UUID) -> RoleConfig:
            with Session(engine) as other:
                other.add(original(other, owner_id))
                other.commit()
            return original(own, owner_id)

        monkeypatch.setattr(configs, "_builtin", raced)
        configs.ensure_builtin(session, owner)
        assert len(session.exec(select(RoleConfig).where(RoleConfig.owner_id == owner)).all()) == 1
