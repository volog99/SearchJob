import json

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.letter import answer_questions, write_letter
from searchjob.cv.fidelity import FidelityError
from searchjob.jobs.models import JobPosting
from searchjob.models import User
from searchjob.profiles.answers import Answer, upsert_answer
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {"name": "Marco Bianchi"}, "patenti": [{"categorie": ["B"]}],
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03"}]}
JOB = JobPosting(title="Carrellista", company="Logistica Brembo")


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="L", sheet=SHEET)  # type: ignore[union-attr]
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _fake(monkeypatch: pytest.MonkeyPatch, paragraphs: list[str]) -> FakeProvider:
    fake = FakeProvider([json.dumps({"paragraphs": paragraphs})] * 3)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def test_letter_with_invented_fact_raises(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch, ["Gentili responsabili,", "Ho la patente C e 20 anni di esperienza."])
    with pytest.raises(FidelityError):
        write_letter(db, profile, JOB)


def test_letter_with_empty_contacts_no_placeholder_left(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _fake(monkeypatch, ["Gentili responsabili,", "sono <NOME_1>, carrellista con patente B.", "Scrivetemi a <EMAIL_9>."])
    paragraphs = write_letter(db, profile, JOB)
    text = " ".join(paragraphs)
    assert "<" not in text and "Marco" in text
    assert "Marco" not in json.dumps(fake.calls, ensure_ascii=False)


def test_answers_only_from_bank_missing_become_pending(db: Session, profile: Profile) -> None:
    upsert_answer(db, profile.id, "Disponibilità a turni", "Sì, anche notturni")
    found, missing = answer_questions(db, profile, ["Disponibilità a turni?", "Preavviso richiesto?"])
    assert found == {"Disponibilità a turni?": "Sì, anche notturni"} and missing == ["Preavviso richiesto?"]
    pending = db.exec(select(Answer).where(Answer.profile_id == profile.id, Answer.pending == True)).all()  # noqa: E712
    assert [a.question for a in pending] == ["Preavviso richiesto?"]


def test_letter_posting_cleaned_before_ai(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    """Testo nascosto, caratteri invisibili e referenti dell'annuncio non arrivano al Copywriter (analisi S2)."""
    from tests.fakes.hostile import HOSTILE, leaks

    fake = _fake(monkeypatch, ["Gentili responsabili,", "sono carrellista con patente B."])
    write_letter(db, profile, JobPosting(title="Carrellista", company="Logistica Brembo", description=HOSTILE,
                                         apply_email="giada.verdoni@aziendafinta.it"))
    assert leaks(fake.calls) == []
    assert "giada.verdoni" not in json.dumps(fake.calls)
