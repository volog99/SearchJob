"""Punti 6–7 di `gate.pre` (spec dell'invio §6.1, §4.7, §6.5): fatti della lettera con la loro origine, filtro
delle frasi fatte senza token, poi il Selezionatore. Solo dati e provider finti: nessun token, nessuna rete."""

import json
import uuid
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import gate
from searchjob.applications import quick_apply as qa
from searchjob.applications.claims import SendClaim
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.applications.preview import Preview
from searchjob.cv import Cited
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {"name": "Marco Bianchi", "phone": "333 123 4567", "email": "marco.finto@esempio.it"},
         "patenti": [{"categorie": ["B"]}],
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03"}]}
GOOD = ("Gentili responsabili,\n\nmi candido per la posizione di carrellista presso Ditta Esempio.\n\n"
        "Lavoro come carrellista presso Logistica Nord e ho la patente B.\n\nResto a disposizione per un colloquio."
        "\n\nMarco Bianchi\n333 123 4567\nmarco.finto@esempio.it")
# le frasi come le ha scritte il Copywriter, con la voce della scheda citata (§6.5)
CITED = (Cited("Gentili responsabili,"), Cited("mi candido per la posizione di carrellista presso Ditta Esempio."),
         Cited("Lavoro come carrellista presso Logistica Nord e ho la patente B.", "work[0]+patenti[0]"),
         Cited("Resto a disposizione per un colloquio."))


@pytest.fixture(autouse=True)
def _setup(db: Session, monkeypatch: pytest.MonkeyPatch) -> Any:
    monkeypatch.setattr(qa, "link_checker", lambda url: True)
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()
    yield
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()


def _fake(db: Session, monkeypatch: pytest.MonkeyPatch, *answers: dict) -> FakeProvider:
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    fake = FakeProvider([json.dumps(a, ensure_ascii=False) for a in answers] or ["{}"])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def _case(db: Session, sheet: dict | None = SHEET) -> tuple[Profile, Application]:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Lettera {uuid.uuid4().hex[:12]}", sheet=sheet)  # type: ignore[union-attr]
    db.add(p)
    db.flush()
    job = Job(profile_id=p.id, status="pronto",
              data={"title": "Carrellista", "company": "Ditta Esempio", "description": "Cercasi carrellista, patente B."})
    db.add(job)
    db.flush()
    db.add(JobMatch(job_id=job.id, profile_id=p.id, score=90))
    app = Application(profile_id=p.id, job_id=job.id, channel="email", status="anteprima")
    db.add(app)
    db.commit()
    return p, app


def _shown(body: str = GOOD, cited: tuple[Cited, ...] = CITED) -> Preview:
    return Preview(id=uuid.uuid4(), channel="email", recipient="hr@ditta-esempio.example", subject="Candidatura",
                   body=body, attachments=["CV.pdf"], cited=cited)


def _claims(db: Session, p: Profile) -> list[SendClaim]:
    db.expire_all()
    return list(db.exec(select(SendClaim).where(SendClaim.profile_id == p.id)).all())


def test_a_good_letter_passes_and_the_signature_never_reaches_the_ai(db: Session,
                                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(db, monkeypatch, {"voto": 8, "debolezze": [], "blocca": False})
    p, app = _case(db)
    v = gate.pre(db, p, app, _shown())
    assert v.ok and not v.needs_confirmation, v.reasons
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert len(fake.calls) == 1 and "Lavoro come carrellista" in sent  # la lettera arriva, la firma no
    for secret in ("333 123 4567", "marco.finto@esempio.it", "Marco Bianchi"):
        assert secret not in sent, secret
    assert len(_claims(db, p)) == 1  # il claim arriva dopo il Selezionatore


@pytest.mark.parametrize("greeting", ["Gentile Laura Verdini,", "Gentile Dott.ssa Laura Verdini,",
                                      "Egregio Sig. Paolo Neri,", "Buongiorno Laura Verdini,", "Cara Laura,"])
def test_the_greeting_with_a_third_person_name_never_reaches_the_ai(db: Session, monkeypatch: pytest.MonkeyPatch,
                                                                    greeting: str) -> None:
    """Email al referente (I3): il saluto ha il nome di una terza persona. Al Selezionatore la lettera va senza
    saluto, e il nome non è un fatto da cercare nel profilo."""
    fake = _fake(db, monkeypatch, {"voto": 8, "debolezze": [], "blocca": False})
    p, app = _case(db)
    v = gate.pre(db, p, app, _shown(GOOD.replace("Gentili responsabili,", greeting)))
    assert v.ok, v.reasons
    sent = json.dumps(fake.calls, ensure_ascii=False)
    assert "Verdini" not in sent and "Neri" not in sent and "Laura" not in sent
    assert "Lavoro come carrellista" in sent


def test_a_letter_without_greeting_keeps_its_first_sentence() -> None:
    """Falso positivo: la prima frase che non è un saluto resta («Gentilmente vi chiedo…» non è un saluto)."""
    from searchjob.applications import selector

    text = "Gentilmente vi chiedo di valutare la mia candidatura.\n\nResto a disposizione."
    assert selector.without_greeting(text) == text
    assert selector.without_greeting("Gentile Laura,\nmi candido.") == "mi candido."


def test_an_invented_fact_blocks_without_the_ai(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(db, monkeypatch, {"voto": 9, "debolezze": [], "blocca": False})
    p, app = _case(db)
    body = GOOD.replace("e ho la patente B.", "e ho dieci anni come saldatore in Fincantieri.")
    v = gate.pre(db, p, app, _shown(body))
    assert (v.ok, v.code) == (False, "fedelta") and "saldatore" in v.reasons[0]
    assert fake.calls == [] and _claims(db, p) == []


def test_cliches_block_without_tokens_and_become_instructions(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(db, monkeypatch, {"voto": 9, "debolezze": [], "blocca": False})
    p, app = _case(db)
    v = gate.pre(db, p, app, _shown(GOOD.replace("Resto a disposizione", "Sono una persona proattiva. Resto")))
    assert (v.ok, v.code) == (False, "selezionatore") and fake.calls == []
    assert any("proattiva" in r for r in v.reasons[1:])  # le istruzioni per rifare la lettera


@pytest.mark.parametrize("answer", [{"voto": 5, "debolezze": ["Lettera generica"], "blocca": False},
                                    {"voto": 9, "debolezze": ["Requisito obbligatorio non dichiarato"], "blocca": True}])
def test_the_selector_says_no(db: Session, monkeypatch: pytest.MonkeyPatch, answer: dict) -> None:
    _fake(db, monkeypatch, answer)
    p, app = _case(db)
    v = gate.pre(db, p, app, _shown())
    assert (v.ok, v.code) == (False, "selezionatore") and v.reasons[1:] == tuple(answer["debolezze"])
    assert f"voto {answer['voto']}/10" in v.reasons[0] and _claims(db, p) == []


def test_ai_down_is_not_a_go_ahead(db: Session) -> None:
    p, app = _case(db)  # nessun provider configurato
    v = gate.pre(db, p, app, _shown())
    assert (v.ok, v.code) == (False, "ai_non_disponibile") and _claims(db, p) == []


def test_with_a_missing_piece_the_selector_spends_nothing(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(db, monkeypatch, {"voto": 9, "debolezze": [], "blocca": False})
    monkeypatch.setattr(gate, "REGISTERED_PIECES", frozenset())
    p, app = _case(db)
    assert gate.pre(db, p, app, _shown()).code == "altro" and fake.calls == []


def test_empty_profile_blocks_the_facts_and_never_errors(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(db, monkeypatch, {"voto": 9, "debolezze": [], "blocca": False})
    p, app = _case(db, sheet=None)
    v = gate.pre(db, p, app, _shown())
    assert (v.ok, v.code) == (False, "fedelta") and fake.calls == []


def test_empty_profile_a_short_generic_letter_reaches_the_selector(db: Session,
                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """Profilo vuoto (§6.5): la lettera breve e generica, senza fatti, non si ferma alla verifica dei fatti."""
    fake = _fake(db, monkeypatch, {"voto": 8, "debolezze": [], "blocca": False})
    p, app = _case(db, sheet=None)
    body = "Gentili responsabili,\n\nmi candido per la posizione di carrellista.\n\nResto a disposizione."
    v = gate.pre(db, p, app, _shown(body, cited=()))
    assert v.ok, v.reasons
    assert len(fake.calls) == 1


def test_a_fact_cited_from_the_wrong_entry_blocks_with_the_sentence_to_fix(db: Session,
                                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    """La voce citata non ha il fatto (un datore inventato): si ferma, e il motivo dice la frase e il fatto."""
    fake = _fake(db, monkeypatch, {"voto": 9, "debolezze": [], "blocca": False})
    p, app = _case(db)
    wrong = "Lavoro come carrellista presso Fincantieri e ho la patente B."
    v = gate.pre(db, p, app, _shown(GOOD.replace(CITED[2].text, wrong),
                                    cited=(*CITED[:2], Cited(wrong, "work[0]+patenti[0]"), CITED[3])))
    assert (v.ok, v.code) == (False, "fedelta") and fake.calls == [] and _claims(db, p) == []
    assert "Fincantieri" in v.reasons[0] and "«Fincantieri»" in v.reasons[1]
    assert "fedelta" in gate.REWRITE  # `send_due` la rifà una volta con `reasons[1:]`


def test_a_letter_edited_by_hand_loses_the_reference_only_where_it_changed(db: Session,
                                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(db, monkeypatch, {"voto": 9, "debolezze": [], "blocca": False})
    p, app = _case(db)
    v = gate.pre(db, p, app, _shown(GOOD.replace("Resto a disposizione", "Abito a Bergamo. Resto a disposizione")))
    assert (v.ok, v.code) == (False, "fedelta") and "Bergamo" in v.reasons[0] and "carrellista" not in v.reasons[0]
    assert fake.calls == []


def test_preferred_company_is_judged_first_then_waits(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(db, monkeypatch, {"voto": 8, "debolezze": [], "blocca": False})
    monkeypatch.setattr(gate.companies, "preferred", lambda session, profile, company: True)
    p, app = _case(db)
    v = gate.pre(db, p, app, _shown())
    assert (v.ok, v.needs_confirmation, v.code) == (True, True, "azienda_preferita") and len(fake.calls) == 1


def test_the_selector_vote_and_reasons_are_written_in_the_log(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(db, monkeypatch, {"voto": 5, "debolezze": ["Troppo generica"], "blocca": False})
    p, app = _case(db)
    assert not gate.pre(db, p, app, _shown()).ok
    detail = db.exec(select(ApplicationEvent.detail).where(ApplicationEvent.application_id == app.id,
                                                          ApplicationEvent.kind == "selezionatore")).one()
    assert detail == "voto 5/10 · Troppo generica"
