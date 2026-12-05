import json
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlmodel import Session, delete

from searchjob.assistant.tools import TOOLS, run_tool
from searchjob.core.tasks import Task
from searchjob.documents.models import Document
from searchjob.jobs.models import Source
from searchjob.profiles.models import Profile
from tests.utils.user import create_random_user


def _doc(db: Session, profile: Profile, name: str, status: str, **kw: Any) -> Document:
    doc = Document(profile_id=profile.id, sha256=name.ljust(64, "0")[:64], original_name=name,
                   storage_path=f"finto/{name}", status=status, **kw)
    db.add(doc)
    db.commit()
    return doc


def _task(db: Session, kind: str, payload: dict, status: str = "queued", minutes_ago: int = 0, **kw: Any) -> Task:
    when = datetime.now(UTC) - timedelta(minutes=minutes_ago)  # non al caricamento: la suite intera dura minuti
    task = Task(kind=kind, payload=payload, status=status, created_at=when, updated_at=when, run_after=when, **kw)
    db.add(task)
    db.commit()
    return task


@pytest.fixture()
def env(db: Session) -> dict[str, Any]:
    db.exec(delete(Task))  # type: ignore[call-overload]  # coda vuota: le posizioni dipendono solo da questo test
    db.commit()
    owner = create_random_user(db)  # utente nuovo: nessun documento lasciato da altri test
    mine, second = Profile(owner_id=owner.id, name="Mio"), Profile(owner_id=owner.id, name="Secondo")
    stranger = create_random_user(db)
    other = Profile(owner_id=stranger.id, name="Altrui")
    db.add_all([mine, second, other])
    db.commit()
    return {"db": db, "mine": mine, "second": second, "other": other}


def test_tool_error_reaches_the_model_without_exception_names() -> None:
    """La risposta del modello va all'utente: non deve poter ripetere «(sqlite3.OperationalError)» (regola 724)."""
    from searchjob.assistant.tools import Tool

    def broken(*_: Any) -> Any:
        raise RuntimeError("(sqlite3.OperationalError) database is locked")

    out = run_tool(Tool("rotto", "finto", "Provo", broken), None, None, {})  # type: ignore[arg-type]
    assert out["errore"].startswith("strumento non riuscito: database is locked"), out


def _status(env: dict[str, Any]) -> dict:
    return run_tool(TOOLS["stato"], env["db"], env["mine"], {})


def test_queue_and_documents_of_current_user_only(env: dict[str, Any]) -> None:
    db, mine, second, other = env["db"], env["mine"], env["second"], env["other"]
    their_doc = _doc(db, other, "segreto-altrui.pdf", "caricato")
    _task(db, "document.extract", {"document_id": str(their_doc.id)}, minutes_ago=30)  # prima in coda, non mia
    _task(db, "search.run", {"profile_id": str(other.id)}, status="error", minutes_ago=5, error="Boom altrui")
    doc = _doc(db, mine, "cv-finto.docx", "caricato")  # un .docx non è nel dubbio: il nome si vede
    _task(db, "document.extract", {"document_id": str(doc.id)}, minutes_ago=12)
    _task(db, "search.run", {"profile_id": str(second.id)}, status="running", minutes_ago=3)
    _task(db, "profile.checks", {"profile_id": str(mine.id)}, status="error", minutes_ago=2,
          error="Errore di rete: timeout\nTraceback (most recent call last): …")
    _task(db, "search.run", {"profile_id": str(mine.id)}, status="done", minutes_ago=1)
    out = _status(env)
    sent = json.dumps(out, ensure_ascii=False)
    assert "altrui" not in sent.lower() and "Boom" not in sent and "Traceback" not in sent
    by_kind = {t["tipo"]: t for t in out["task"]}
    assert set(by_kind) == {"Lettura di un documento", "Ricerca annunci", "Controllo del profilo"}
    reading = by_kind["Lettura di un documento"]
    assert reading["stato"] == "in coda" and reading["posizione_in_coda"] == 2 and reading["da"] == "12 minuti"
    assert reading["documento"] == "cv-finto.docx"
    assert by_kind["Ricerca annunci"]["stato"] == "in corso" and by_kind["Ricerca annunci"]["profilo"] == "Secondo"
    assert by_kind["Controllo del profilo"]["stato"] == "non riuscito"
    assert by_kind["Controllo del profilo"]["errore"] == "Errore di rete: timeout"
    [document] = out["documenti"]
    assert document["nome"] == "cv-finto.docx" and document["stato"] == "in coda per la lettura"


def test_identity_documents_are_not_named_and_old_errors_hidden(env: dict[str, Any]) -> None:
    db, mine = env["db"], env["mine"]
    _doc(db, mine, "carta-identita-mario.jpg", "testo_estratto", category="identita")
    _doc(db, mine, "vecchio.pdf", "errore", status_message="illeggibile",
         created_at=datetime.now(UTC) - timedelta(days=30))
    _task(db, "search.run", {"profile_id": str(mine.id)}, status="error", minutes_ago=60 * 24 * 10, error="vecchio")
    out = _status(env)
    sent = json.dumps(out, ensure_ascii=False)
    assert "mario" not in sent and "vecchio" not in sent and out["task"] == []
    assert out["documenti"] == [{"nome": "documento d'identità", "stato": "testo letto, analisi in corso",
                                 "da": out["documenti"][0]["da"]}]


def test_identity_documents_not_yet_classified_are_not_named(env: dict[str, Any]) -> None:
    """Prima dell'archiviazione (in attesa di conferma o riconosciuto sul PC) il nome del file non va all'assistente."""
    db, mine = env["db"], env["mine"]
    _doc(db, mine, "CI_Rossini_Giulia.jpg", "da_confermare")
    _doc(db, mine, "scansione-rossini.pdf", "testo_estratto",
         text="CARTA DI IDENTITA\nC<ITACA00000AA0<<<<<<<<<<<<<<<\nROSSINI<<GIULIA<<<<<<<<<<<<<<<<")
    _doc(db, mine, "rossini-retro.jpg", "caricato")  # foto non ancora letta: può essere un documento d'identità
    _doc(db, mine, "dati-rossini.docx", "da_confermare")  # in attesa: testo già tolto, un .docx non è nel dubbio
    _doc(db, mine, "cv-finto.pdf", "testo_estratto", text="Curriculum vitae")
    out = _status(env)
    sent = json.dumps(out, ensure_ascii=False)
    assert "ossini" not in sent and "cv-finto.pdf" in sent
    assert sorted(d["nome"] for d in out["documenti"]) == [
        "cv-finto.pdf", "documento d'identità", *["documento da riconoscere"] * 3]


def test_empty_state_and_sources_to_fix(env: dict[str, Any]) -> None:
    db, mine = env["db"], env["mine"]
    assert _status(env)["task"] == [] and _status(env)["documenti"] == []
    db.add(Source(profile_id=mine.id, kind="jooble", name="Jooble", status="da_configurare",
                  last_error="Jooble: inserisci la chiave API"))
    db.commit()
    [source] = _status(env)["fonti_da_sistemare"]
    assert source == {"fonte": "Jooble", "stato": "da configurare", "messaggio": "Jooble: inserisci la chiave API"}


def test_health_documents_are_not_named(env: dict[str, Any]) -> None:
    _doc(env["db"], env["mine"], "verbale-invalidita-mario.pdf", "testo_estratto", category="salute")
    assert _status(env)["documenti"][0]["nome"] == "documento sanitario"
