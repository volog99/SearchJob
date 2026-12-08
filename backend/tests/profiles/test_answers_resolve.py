"""Contratto di `resolve` (spec 2026-12-07 §4.5): in modalità automatica vale solo la provenienza esatta."""

import uuid

import pytest
from sqlmodel import Session, select

from searchjob.affinity import model
from searchjob.core.config import settings
from searchjob.models import User
from searchjob.profiles import answers
from searchjob.profiles.models import Profile
from tests.fakes.fake_encoder import fake_encode


def _profile(db: Session) -> Profile:
    owner = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one()
    p = Profile(owner_id=owner.id, name=f"Banca {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def test_a_similar_question_is_missing_in_auto_mode(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    p = _profile(db)
    answers.upsert_answer(db, p.id, "Hai la patente B?", "Sì")
    called: list[str] = []
    monkeypatch.setattr(answers, "find_answer", lambda *a, **k: called.append("find_answer"))
    got = answers.resolve(db, p, "Hai la patente B e un'auto?", "patente", auto=True)
    assert isinstance(got, answers.Missing) and got.question == "Hai la patente B e un'auto?"
    assert called == []  # la somiglianza non si cerca mai da solo


def test_empty_profile_gives_missing_not_an_error(db: Session) -> None:
    p = _profile(db)
    for auto in (True, False):
        assert isinstance(answers.resolve(db, p, "Quando puoi iniziare?", "disponibilita", auto=auto), answers.Missing)


def test_resolved_without_ref_is_not_usable_in_auto_mode() -> None:
    assert answers.usable_in_auto(answers.Resolved(text="Sì", source="banca", ref="answer:1")) is True
    assert answers.usable_in_auto(answers.Resolved(text="Sì", source="banca", ref="")) is False
    assert answers.usable_in_auto(answers.Resolved(text="Sì", source="somiglianza", ref="answer:1")) is False


SHEET = {"basics": {"name": "Ada Finta", "email": "ada.finta@example.com", "location": {"city": "Borgofinto"}}}


def _auto(db: Session, p: Profile, question: str, kind: str = "patente") -> answers.Resolved | answers.Missing:
    return answers.resolve(db, p, question, kind, auto=True)


def test_profile_field_comes_with_its_proof(db: Session) -> None:
    p = _profile(db)
    p.sheet = SHEET
    db.add(p)
    db.commit()
    assert _auto(db, p, "Città di residenza", "citta") == answers.Resolved("Borgofinto", "profilo", "profilo:citta")
    assert _auto(db, p, "Email", "email").source == "profilo"  # type: ignore[union-attr]


def test_the_profile_title_is_not_the_user_name_in_auto_mode(db: Session) -> None:
    p = _profile(db)  # scheda vuota: `p.name` è il nome del profilo («Banca …»), non della persona
    for kind in ("nome", "cognome", "nome_completo"):
        assert isinstance(_auto(db, p, "Nome", kind), answers.Missing)


def test_exact_wording_is_the_bank(db: Session) -> None:
    p = _profile(db)
    item = answers.upsert_answer(db, p.id, "Hai la patente B?", "Sì")
    assert _auto(db, p, "  HAI la patente B  ") == answers.Resolved("Sì", "banca", f"answer:{item.id}")
    answers.add_pending_question(db, p.id, "Preavviso?")
    assert isinstance(_auto(db, p, "Preavviso?", "disponibilita"), answers.Missing)


@pytest.mark.parametrize("kind", ["sensibile", "identita", "ral_attuale"])
def test_forbidden_kinds_are_never_answered(db: Session, kind: str) -> None:
    p = _profile(db)
    answers.upsert_answer(db, p.id, "Domanda riservata", "valore")
    for auto in (True, False):
        assert isinstance(answers.resolve(db, p, "Domanda riservata", kind, auto=auto), answers.Missing)


def test_manual_similarity_is_declared_and_skips_yes_no_numbers_dates(db: Session) -> None:
    p = _profile(db)
    item = answers.upsert_answer(db, p.id, "Quando puoi iniziare a lavorare?", "Subito")
    similar = "Quando puoi iniziare a lavorare con noi?"
    got = answers.resolve(db, p, similar, "disponibilita", auto=False)
    assert got == answers.Resolved("Subito", "somiglianza", f"answer:{item.id}")
    assert isinstance(_auto(db, p, similar, "disponibilita"), answers.Missing)
    for value in ("Sì, certo", "No", "Non ancora", "Nessun preavviso", "Certo", "Dal 12/01/2027", "28000"):
        answers.upsert_answer(db, p.id, item.question, value)
        assert isinstance(answers.resolve(db, p, similar, "disponibilita", auto=False), answers.Missing)
    answers.upsert_answer(db, p.id, item.question, "Nord Italia")  # «Nord» non è un «No»
    assert isinstance(answers.resolve(db, p, similar, "disponibilita", auto=False), answers.Resolved)


def test_confirmed_alias_is_used_and_follows_the_answer(db: Session) -> None:
    p = _profile(db)
    item = answers.upsert_answer(db, p.id, "Hai la patente B?", "Sì")
    asked = "Possiedi la patente di guida B?"
    assert isinstance(_auto(db, p, asked), answers.Missing)
    alias = answers.confirm_alias(db, p.id, asked, item.id)
    assert alias is not None
    assert _auto(db, p, asked) == answers.Resolved("Sì", "alias", f"alias:{alias.id}")
    answers.upsert_answer(db, p.id, "Hai la patente B?", "No")
    assert _auto(db, p, asked).text == "No"  # type: ignore[union-attr]
    other = answers.upsert_answer(db, p.id, "Hai la patente C?", "Sì")
    again = answers.confirm_alias(db, p.id, asked, other.id)  # la conferma nuova sostituisce la vecchia
    assert again is not None and again.id == alias.id and again.answer_id == other.id


def test_alias_cannot_point_to_another_profile_or_to_a_pending_question(db: Session) -> None:
    mine, other = _profile(db), _profile(db)
    foreign = answers.upsert_answer(db, other.id, "Hai la patente B?", "Sì")
    pending = answers.add_pending_question(db, mine.id, "Preavviso?")
    own = answers.upsert_answer(db, mine.id, "Hai la patente B?", "Sì")
    assert answers.confirm_alias(db, mine.id, "Patente?", foreign.id) is None
    assert answers.confirm_alias(db, mine.id, "Quanto preavviso?", pending.id) is None
    assert answers.confirm_alias(db, mine.id, "???", own.id) is None


def test_aliases_are_deleted_with_the_profile(db: Session) -> None:
    p = _profile(db)
    item = answers.upsert_answer(db, p.id, "Hai la patente B?", "Sì")
    answers.confirm_alias(db, p.id, "Patente B?", item.id)
    pid = p.id
    db.delete(p)
    db.commit()
    assert db.exec(select(answers.AnswerAlias).where(answers.AnswerAlias.profile_id == pid)).all() == []


def test_suggestion_proposes_but_never_confirms(db: Session) -> None:
    p = _profile(db)
    assert answers.suggest_alias(db, p.id, "Hai la patente B?") is None  # banca vuota
    item = answers.upsert_answer(db, p.id, "Hai la patente di guida B?", "Sì")
    asked = "Patente di guida B, hai la?"
    model.set_encoder(fake_encode)
    try:
        found = answers.suggest_alias(db, p.id, asked)
        assert found is not None and found.id == item.id
        assert answers.suggest_alias(db, p.id, "Quale preavviso richiedi?") is None
    finally:
        model.set_encoder(None)
    assert isinstance(_auto(db, p, asked), answers.Missing)


def test_find_answer_is_never_called_in_auto_mode(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*_a: object, **_k: object) -> None:
        raise AssertionError("find_answer in automatico")

    p = _profile(db)
    item = answers.upsert_answer(db, p.id, "Hai la patente B?", "Sì")
    answers.confirm_alias(db, p.id, "Patente B?", item.id)
    monkeypatch.setattr(answers, "find_answer", boom)
    for question in ("Hai la patente B?", "Patente B?", "Hai la patente B e un'auto?", ""):
        for kind in ("patente", "aperta", "email"):
            _auto(db, p, question, kind)


@pytest.mark.parametrize("question", ["Qual è la tua RAL attuale?", "Comune di nascita", "Data di nascita",
                                      "Inserisci il codice di verifica", "Codice OTP", "Risolvi il CAPTCHA",
                                      "Numero di passaporto", "Appartieni alle categorie protette?"])
def test_reserved_questions_are_recognised_from_the_text(db: Session, question: str) -> None:
    p = _profile(db)
    p.sheet = SHEET
    db.add(p)
    db.commit()
    answers.upsert_answer(db, p.id, question, "valore")
    for kind in ("citta", "aperta", "codice"):  # il `kind` di chi chiama può essere sbagliato
        for auto in (True, False):
            assert isinstance(answers.resolve(db, p, question, kind, auto=auto), answers.Missing)
