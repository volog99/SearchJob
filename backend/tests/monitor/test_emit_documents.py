"""Documenti nel monitor: solo il tipo, da elenco chiuso, dopo il riconoscimento sul PC e dopo l'analisi. Il testo
libero dell'Analista diventa «Documento»; nome del file e testo non passano mai. Documenti e provider finti."""

import json
from collections.abc import Generator
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob import monitor
from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.core import tasks
from searchjob.core.config import settings
from searchjob.documents.ingest import ingest_upload
from searchjob.models import User
from searchjob.privacy import consent_tokens
from searchjob.profiles import proposals  # noqa: F401 - registra `document.analyze`
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

MRZ = "C<ITACA00000AA0<<<<<<<<<<<<<<<\n8001014M3001019ITA<<<<<<<<<<<0\nBIANCHI<<MARCO<<<<<<<<<<<<<<<<"


def analyst(doc_type: str | None) -> str:
    return json.dumps({"doc_type": doc_type, "category": "lavoro", "expiry": None, "patches": []})


@pytest.fixture()
def env(db: Session, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Generator[dict[str, Any]]:
    from searchjob.core import files
    from searchjob.core.vault import vault

    monkeypatch.setattr(files, "FILES_DIR", tmp_path)
    vault.reset()
    vault.setup("password-test")
    consent_tokens.clear()
    db.exec(delete(tasks.Task))  # type: ignore[call-overload]
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    profile = Profile(owner_id=owner.id, name="Marco", sheet={"basics": {"name": "Marco Bianchi"}})
    db.add(profile)
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.add(RoleSetting(role="lettore_foto", chosen_at=datetime.now(UTC)))
    db.commit()
    db.refresh(profile)
    fakes = {"cloud": FakeProvider([])}
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fakes[conn.label])
    monitor.clear()
    yield {"db": db, "profile": profile, "fakes": fakes}
    monitor.clear()
    db.rollback()
    for table in (tasks.Task, AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.commit()


def _types() -> list[str]:
    return [e.event.document_type for e in monitor.since(None)[1] if e.event.type == "documento"]  # type: ignore[union-attr]


def _upload(env: dict[str, Any], name: str, text: str) -> None:
    ingest_upload(env["db"], env["profile"], name, text.encode("utf-8"))
    for _ in range(2):  # lettura, poi analisi
        tasks.run_pending(ignore_schedule=True)


@pytest.mark.parametrize(("answer", "shown"), [
    ("Cedolino paga", ["Cedolino paga"]),
    ("Lettera di Mario Rossi del 3 marzo", ["Documento"]),  # testo libero dell'Analista
    (None, []),  # tipo non noto: nessun evento
])
def test_type_after_the_analysis_from_the_closed_list(env: dict[str, Any], answer: str | None,
                                                      shown: list[str]) -> None:
    env["fakes"]["cloud"].responses = [analyst(answer)] * 5
    _upload(env, "busta-paga-marco-bianchi.txt", "Retribuzione del mese di ottobre, netto in busta")
    assert _types() == shown
    dump = str(monitor.since(None)[1])
    assert "marco-bianchi" not in dump and "Retribuzione" not in dump and "Mario Rossi" not in dump


def test_identity_recognized_on_the_pc_shows_only_its_type(env: dict[str, Any]) -> None:
    _upload(env, "documento-marco.txt", f"CARTA DI IDENTITA\nCognome BIANCHI Nome MARCO\n{MRZ}")
    assert _types() and set(_types()) == {"Carta d'identità"}
    assert env["fakes"]["cloud"].calls == []  # riconosciuto sul PC, nessun invio
    dump = str(monitor.since(None)[1])
    assert "BIANCHI" not in dump and "documento-marco" not in dump
