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


def test_the_letter_keeps_the_cited_entries_and_the_text_stays_clean(db: Session, profile: Profile,
                                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    """Spec dell'invio §6.5: il Copywriter cita la voce dopo ogni frase con un fatto; il testo che parte è pulito, i
    riferimenti restano a parte. Al cloud vanno gli identificativi delle voci."""
    from searchjob.cv import Cited

    fake = _fake(monkeypatch, ["Gentili responsabili,",
                               "Lavoro come carrellista presso Logistica Nord [[work[0]]]. Ho la patente B. "
                               "[[ patenti[0] ]] Mi piace il lavoro in squadra.",
                               "Resto a disposizione [[]]."])
    letter = write_letter(db, profile, JOB)
    assert list(letter) == ["Gentili responsabili,", "Lavoro come carrellista presso Logistica Nord. Ho la patente B. "
                            "Mi piace il lavoro in squadra.", "Resto a disposizione."]
    assert letter.cited == (Cited("Gentili responsabili,"), Cited("Lavoro come carrellista presso Logistica Nord.",
                                                                  "work[0]"),
                            Cited("Ho la patente B.", "patenti[0]"), Cited("Mi piace il lavoro in squadra."),
                            Cited("Resto a disposizione."))
    sent = fake.sent_text()
    assert '"id": "work[0]"' in sent and '"riferimenti": true' in sent and "Marco" not in sent


def test_a_malformed_reference_never_reaches_the_text_and_counts_as_none(db: Session, profile: Profile,
                                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    """Revisione #241: un segno `[[…]]` scritto male si toglie dal testo e la frase resta senza riferimento."""
    _fake(monkeypatch, ["Gentili responsabili,",
                        "Lavoro presso Logistica Nord [[Work 0]]. Ho la patente B [[patenti[0]. Uso il muletto "
                        "work[0]]]. Resto a disposizione]] [[work[0]]]"])
    letter = write_letter(db, profile, JOB)
    text = "\n".join(letter)
    assert "[[" not in text and "]]" not in text and "work" not in text and "Work" not in text, text
    assert "Lavoro presso Logistica Nord." in text and "Ho la patente B." in text
    assert "Resto a disposizione" in text and "Uso il muletto." in text  # il segno va via, la parola resta
    assert [c.ref for c in letter.cited] == [None] * len(letter.cited)


def test_a_letter_without_references_has_only_free_sentences(db: Session, profile: Profile,
                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    """Un modello che non cita nulla: le frasi restano senza riferimento (in «Da solo» i fatti bloccano)."""
    _fake(monkeypatch, ["Gentili responsabili,", "sono carrellista con patente B. Grazie."])
    letter = write_letter(db, profile, JOB)
    assert [c.ref for c in letter.cited] == [None, None, None]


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
