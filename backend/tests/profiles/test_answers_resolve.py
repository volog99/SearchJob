"""Contratto di `resolve` (spec 2026-12-07 §4.5): in modalità automatica vale solo la provenienza esatta."""

import uuid

import pytest
from sqlmodel import Session, select

from searchjob.core.config import settings
from searchjob.models import User
from searchjob.profiles import answers
from searchjob.profiles.models import Profile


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
