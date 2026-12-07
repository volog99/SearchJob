"""`gate.final` (spec dell'invio §6.1, §13): controllo subito prima del clic su «Invia», sui campi compilati.

I valori presi dal profilo non arrivano mai all'AI (né al cloud né al modello locale): si confrontano qui e partono
solo segnaposti tipizzati. Solo dati e provider finti: nessun token."""

import json
import uuid
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import gate
from searchjob.applications.gate import Filled
from searchjob.applications.models import Application
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

BASICS = {"name": "Mario Bianchi", "email": "mario.bianchi@esempio.it", "phone": "+39 333 123 4567",
          "url": "https://www.linkedin.com/in/mario-bianchi-finto/", "birthDate": "15/03/1990",
          "location": {"address": "Via Garibaldi 12", "postalCode": "23900", "city": "Lecco"}}
SHEET = {"basics": BASICS,
         "work": [{"name": "Ditta Finta Srl", "position": "Magazziniere", "startDate": "01/2018", "endDate": "01/2024"}],
         "skills": [{"name": "Carrello elevatore"}]}
FROM_PROFILE = [("telefono", "333 123 4567"), ("linkedin", "https://www.linkedin.com/in/mario-bianchi-finto/"),
                ("data_nascita", "15/03/1990"), ("indirizzo", "Via Garibaldi 12"), ("cap", "23900"),
                ("nome_completo", "Mario Bianchi"), ("email", "mario.bianchi@esempio.it")]
FREE = "RAL 35.000, disponibile dal 15/03/2027, abito a Lecco"
SECRETS = ["333 123 4567", "3331234567", "mario-bianchi-finto", "15/03/1990", "Garibaldi", "23900", "35.000",
           "15/03/2027", "Lecco", "Mario", "Bianchi", "mario.bianchi@esempio.it", "RSSMRA80A01H501X", "AB12345"]
OK = {"voto": 8, "debolezze": [], "blocca": False}


@pytest.fixture()
def env(db: Session, monkeypatch: pytest.MonkeyPatch) -> Any:
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Mario Bianchi", sheet=SHEET)  # type: ignore[union-attr]
    db.add(p)
    db.flush()
    from searchjob.jobs.models import Job

    job = Job(profile_id=p.id, status="pronto", data={"title": "Magazziniere", "company": f"Ditta {uuid.uuid4().hex[:6]}",
                                                       "description": "Cerchiamo un magazziniere con patente B."})
    db.add(job)
    db.flush()
    app = Application(profile_id=p.id, job_id=job.id, channel="form", status="in_compilazione")
    db.add(app)
    db.commit()
    yield {"db": db, "profile": p, "app": app}
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()


def _provider(env: Any, monkeypatch: pytest.MonkeyPatch, answer: dict | None = None, *,
              local: bool = False) -> FakeProvider:
    db = env["db"]
    db.add(ProviderConnection(kind="locale", provider="ollama", label="PC") if local
           else ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    fake = FakeProvider([json.dumps(answer or OK, ensure_ascii=False)] * 2, is_local=local)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def _profile_fields() -> list[Filled]:
    return [Filled(canonical=c, text=t, source="profilo", ref=f"profilo.{c}") for c, t in FROM_PROFILE]


@pytest.fixture()
def all_pieces(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)


@pytest.mark.parametrize("local", [False, True])
def test_no_profile_value_reaches_the_ai(env: Any, monkeypatch: pytest.MonkeyPatch, local: bool) -> None:
    """§6.1 e §13: data di nascita nuda, LinkedIn, telefono, indirizzo e codici non arrivano mai al provider finto,
    né al cloud né al modello locale; arrivano i segnaposti tipizzati."""
    fake = _provider(env, monkeypatch, local=local)
    filled = [*_profile_fields(),
              Filled(canonical="ral", text=FREE, source="banca", ref="r1"),
              Filled(canonical="aperta", text="CF RSSMRA80A01H501X, matricola: AB12345", source="banca", ref="r2"),
              Filled(canonical="cv", text="CV_Mario_Bianchi.pdf", source="profilo", ref="cv", file=True)]
    assert gate.final(env["db"], env["app"], filled, auto=False) is None
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert len(fake.calls) == 1
    for secret in SECRETS:
        assert secret not in sent, secret
    for token in ("<TELEFONO:ok>", "<URL_PROFILO:ok>", "<DATA_NASCITA:ok>", "<INDIRIZZO:ok>", "<CODICE:ok>",
                  "<IMPORTO>", "<DATA>", "<CITTA>", "<CODICE>"):
        assert token in sent, token
    assert "CV_" not in sent  # i file non vanno mai


def test_the_example_sentence_from_the_bank_sends_no_value(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _provider(env, monkeypatch)
    assert gate.final(env["db"], env["app"], [Filled("ral", FREE, "banca", "r1")], auto=False) is None
    sent = fake.sent_text()
    assert "RAL <IMPORTO>, disponibile dal <DATA>, abito a <CITTA>" in sent
    assert not any(x in sent for x in ("35.000", "15/03/2027", "Lecco"))


@pytest.mark.parametrize(("canonical", "text"), [("telefono", "333 999 8888"), ("data_nascita", "16/03/1990"),
                                                  ("linkedin", "https://linkedin.com/in/altro")])
def test_a_value_different_from_the_profile_blocks_without_the_ai(env: Any, monkeypatch: pytest.MonkeyPatch,
                                                                   canonical: str, text: str) -> None:
    fake = _provider(env, monkeypatch)
    filled = [Filled(canonical, text, "profilo", f"profilo.{canonical}"), Filled("ral", FREE, "banca", "r1")]
    block = gate.final(env["db"], env["app"], filled, auto=False)
    assert block is not None and block.code == "fedelta" and "profilo" in block.reason
    assert fake.calls == []  # nessuna chiamata all'LLM


def test_only_profile_fields_need_no_ai(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _provider(env, monkeypatch)
    assert gate.final(env["db"], env["app"], _profile_fields(), auto=False) is None
    assert fake.calls == []


@pytest.mark.parametrize(("source", "ref"), [("somiglianza", ""), ("banca", "")])
def test_auto_send_refuses_a_similar_or_unproven_answer(env: Any, monkeypatch: pytest.MonkeyPatch,
                                                        all_pieces: None, source: str, ref: str) -> None:
    fake = _provider(env, monkeypatch)
    block = gate.final(env["db"], env["app"], [Filled("aperta", "Mi piace il lavoro di squadra.", source, ref)],
                       auto=True)  # type: ignore[arg-type]
    assert block is not None and block.code == "domanda_senza_risposta" and fake.calls == []


def test_manual_click_treats_a_similar_answer_as_free_text(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _provider(env, monkeypatch)
    filled = [Filled("aperta", "Abito a Lecco dal 2019.", "somiglianza", "")]
    assert gate.final(env["db"], env["app"], filled, auto=False) is None
    assert len(fake.calls) == 1 and "<CITTA>" in fake.sent_text() and "Lecco" not in fake.sent_text()


def test_auto_send_with_exact_answers_reaches_the_selector(env: Any, monkeypatch: pytest.MonkeyPatch,
                                                           all_pieces: None) -> None:
    fake = _provider(env, monkeypatch)
    assert gate.final(env["db"], env["app"], [*_profile_fields(), Filled("ral", FREE, "banca", "r1")],
                      auto=True) is None
    assert len(fake.calls) == 1


def test_selector_says_no_and_nothing_is_redone(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _provider(env, monkeypatch, {"voto": 5, "debolezze": ["La risposta sulla RAL è vaga"], "blocca": False})
    block = gate.final(env["db"], env["app"], [Filled("ral", FREE, "banca", "r1")], auto=False)
    assert block is not None and block.code == "selezionatore" and "RAL è vaga" in block.reason
    assert len(fake.calls) == 1  # in `final` non si rifà nulla (§4.7)


def test_selector_unavailable_blocks(env: Any) -> None:
    block = gate.final(env["db"], env["app"], [Filled("ral", FREE, "banca", "r1")], auto=False)  # nessun provider
    assert block is not None and block.code == "ai_non_disponibile"
    assert "Error" not in block.reason and "Failed" not in block.reason  # regola 165


def test_letter_answer_with_an_invented_fact_blocks_without_the_ai(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _provider(env, monkeypatch)
    text = "Ho lavorato dieci anni come saldatore in Fincantieri."
    block = gate.final(env["db"], env["app"], [Filled("aperta", text, "lettera", "lettera")], auto=False)
    assert block is not None and block.code == "fedelta" and fake.calls == []


def test_letter_answer_that_betrays_the_ai_blocks(env: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _provider(env, monkeypatch)
    text = "Ecco la versione corretta: sono disponibile da subito."
    block = gate.final(env["db"], env["app"], [Filled("aperta", text, "lettera", "lettera")], auto=False)
    assert block is not None and block.code == "selezionatore" and fake.calls == []


def test_preferred_company_waits_for_the_boss(env: Any, monkeypatch: pytest.MonkeyPatch, all_pieces: None) -> None:
    monkeypatch.setattr(gate.companies, "preferred", lambda session, profile, company: True)
    block = gate.final(env["db"], env["app"], _profile_fields(), auto=True)
    assert block is not None and block.code == "azienda_preferita"
    assert gate.final(env["db"], env["app"], _profile_fields(), auto=False) is None  # il capo ha già confermato


def test_empty_profile_blocks_a_field_said_to_come_from_it(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Vuoto {uuid.uuid4().hex[:6]}")  # type: ignore[union-attr]
    db.add(p)
    db.flush()
    from searchjob.jobs.models import Job

    job = Job(profile_id=p.id, status="pronto", data={})
    db.add(job)
    db.flush()
    app = Application(profile_id=p.id, job_id=job.id, channel="form", status="in_compilazione")
    db.add(app)
    db.commit()
    block = gate.final(db, app, [Filled("telefono", "3331234567", "profilo", "profilo.telefono")], auto=False)
    assert block is not None and block.code == "fedelta"
    assert gate.final(db, app, [], auto=False) is None  # niente compilato, niente da controllare
