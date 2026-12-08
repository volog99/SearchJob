"""Selezionatore severo (spec dell'invio §4.7): filtro delle frasi fatte senza token, poi il ruolo via `run_role`.

Solo dati e provider finti: nessun token."""

import json
import uuid
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import privacy_note, selector
from searchjob.models import User
from searchjob.privacy import Data
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider


@pytest.fixture()
def profile(db: Session) -> Any:
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Selezionatore {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    yield p
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()


@pytest.mark.parametrize(("text", "found"), [
    ("Sono una persona dinamica e proattiva.", "proattiv"),
    ("Sono molto appassionato di logistica.", "appassionat"),
    ("Ho una comprovata esperienza nel settore.", "comprovata esperienza"),
    ("Ecco la lettera di presentazione richiesta:", "ecco la lettera"),
    ("Mi scuso, ecco la versione corretta.", "mi scuso"),
    ("Gentile [Nome dell'azienda], vi scrivo", "[nome"),
    ("Here is the revised cover letter.", "here is"),
])
def test_cliches_and_ai_leaks_are_found_without_tokens(text: str, found: str) -> None:
    assert any(found in item.lower() for item in selector.cliches(text))


@pytest.mark.parametrize("text", [
    "Ho lavorato due anni come magazziniere presso Ditta Finta.",
    "Inoltre ho la patente B e uso il carrello elevatore.",
    "Sono disponibile a un colloquio.",
    "Ho gestito il dinamometro del reparto prove.",  # «dinamo…» non è «dinamico»
    "Ho corretto le bolle di consegna errate.",
])
def test_ordinary_sentences_are_not_cliches(text: str) -> None:
    """Falso positivo: frasi comuni di una lettera vera."""
    assert selector.cliches(text) == []


def _fake(monkeypatch: pytest.MonkeyPatch, answer: dict) -> FakeProvider:
    fake = FakeProvider([json.dumps(answer, ensure_ascii=False)] * 2)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


@pytest.mark.parametrize(("answer", "passes"), [
    ({"voto": 8, "debolezze": [], "blocca": False}, True),
    ({"voto": 7, "debolezze": ["Chiusura un po' lunga"], "blocca": False}, True),
    ({"voto": 6, "debolezze": ["Lettera generica"], "blocca": False}, False),  # sotto 7 blocca sempre
    ({"voto": 9, "debolezze": ["Requisito obbligatorio mancante non dichiarato"], "blocca": True}, False),
])
def test_judge_blocks_under_seven_or_with_a_serious_weakness(db: Session, profile: Any,
                                                            monkeypatch: pytest.MonkeyPatch, answer: dict,
                                                            passes: bool) -> None:
    _fake(monkeypatch, answer)
    verdict = selector.judge(db, profile.id, {"compito": "lettera", "lettera": "Gentili responsabili, …"})
    assert verdict.passes is passes
    assert verdict.weaknesses == tuple(answer["debolezze"])


def test_judge_declares_the_data_it_sends(db: Session, profile: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def spy(role: str, payload: dict, **kw: Any) -> dict:
        seen.update(kw, role=role)
        return {"voto": 8, "debolezze": [], "blocca": False}

    monkeypatch.setattr(selector, "run_role", spy)
    selector.judge(db, profile.id, {"compito": "risposte", "risposte": []})
    assert seen["role"] == "selezionatore" and seen["data"] is Data.PERSONAL_TEXT


def test_ai_down_is_not_a_pass(db: Session, profile: Any) -> None:
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()
    with pytest.raises(runner.AllModelsFailed):
        selector.judge(db, profile.id, {"compito": "lettera", "lettera": "Gentili responsabili, …"})


def test_signature_is_split_from_the_letter() -> None:
    from searchjob.applications.redact import Known

    known = Known.from_sheet({"basics": {"name": "Mario Bianchi", "phone": "333 123 4567"}},
                             contacts={"email": "mario@esempio.it"})
    body = "Gentili responsabili,\n\nmi candido.\n\nMario Bianchi\n333 123 4567\nmario@esempio.it"
    letter, signature = selector.split_signature(body, known, privacy_note.LINE)
    assert letter == "Gentili responsabili,\n\nmi candido."
    assert signature == "\n\nMario Bianchi\n333 123 4567\nmario@esempio.it"
    assert selector.split_signature("Solo testo.", known, privacy_note.LINE) == ("Solo testo.", "")
    assert selector.split_signature("Testo.", Known(), privacy_note.LINE) == ("Testo.", "")  # profilo vuoto: nessuna firma
    # la riga dell'informativa del primo contatto (I3) sta dopo la firma e resta nella coda, anche senza firma
    from searchjob.applications.privacy_note import LINE

    assert selector.split_signature(f"{body}\n\n{LINE}", known, privacy_note.LINE) == (letter, f"{signature}\n\n{LINE}")
    assert selector.split_signature(f"Testo.\n\n{LINE}", Known(), privacy_note.LINE) == ("Testo.", f"\n\n{LINE}")
    # falso positivo: una lettera che parla di trattamento dei dati senza la riga intera resta lettera
    assert selector.split_signature("Testo sul trattamento dei dati.", Known(), privacy_note.LINE)[1] == ""


def test_privacy_note_stays_with_the_signature_not_with_the_facts() -> None:
    """La riga dell'informativa (I3) non passa dalla verifica dei fatti (I1b) e resta dopo la lettera rifatta."""
    from types import SimpleNamespace

    from searchjob.applications.redact import Known

    known = Known.of(SimpleNamespace(sheet={"basics": {"name": "Mario Finto"}}, contacts={}, name="Mario Finto"))
    for body in ("Vi scrivo.\n\nMario Finto", "Vi scrivo."):
        letter, tail = selector.split_signature(f"{body}\n\n{privacy_note.LINE}", known, privacy_note.LINE)
        assert letter == "Vi scrivo." and tail.endswith(privacy_note.LINE)
