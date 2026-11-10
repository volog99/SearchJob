"""Trattativa (spec Confronto offerte §2, §4, §6): niente retribuzione attuale, niente nomi di altre aziende."""

import json

import pytest
from sqlmodel import Session

from searchjob.cv.fidelity import FidelityError
from searchjob.offers import negotiate
from searchjob.offers.service import update_offer
from searchjob.profiles.models import Profile

from .test_service import _offer, profile  # noqa: F401 - fixture condivisa


def test_payload_hides_other_companies_unless_allowed(db: Session, profile: Profile) -> None:  # noqa: F811
    mine = _offer(db, profile, company="Orobica Food", salary_min=27000, salary_unit="ral",
                  description="Qual è la sua retribuzione attuale? CCNL Alimentari industria")
    other = _offer(db, profile, company="Brembo Parts Segreta", salary_min=29000, salary_unit="ral")
    update_offer(db, other, {"ral": 29000})
    closed = json.dumps(negotiate.build_payload(db, profile, mine, cite_others=False), ensure_ascii=False)
    assert "29000" not in closed and "Brembo" not in closed and "risposta_retribuzione_attuale" in closed
    allowed = json.dumps(negotiate.build_payload(db, profile, mine, cite_others=True), ensure_ascii=False)
    assert "29000" in allowed and "Brembo" not in allowed  # la cifra sì, il nome mai


def test_missing_ral_asks_for_it(db: Session, profile: Profile) -> None:  # noqa: F811
    app = _offer(db, profile)
    with pytest.raises(ValueError, match="RAL"):
        negotiate.draft(db, profile, app.id)


def test_invented_title_fails_fidelity(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    app = _offer(db, profile, salary_min=27000, salary_unit="ral")
    invented = {"paragraphs": ["Grazie per la proposta.", "Con la mia laurea in ingegneria chiedo 30.000 €."]}
    monkeypatch.setattr(negotiate, "run_role", lambda *a, **k: invented)
    with pytest.raises(FidelityError):
        negotiate.draft(db, profile, app.id)
    honest = {"paragraphs": ["Grazie per la proposta, il ruolo mi interessa.", "Vi chiederei una revisione dopo sei mesi."]}
    monkeypatch.setattr(negotiate, "run_role", lambda *a, **k: honest)
    assert "revisione dopo sei mesi" in negotiate.draft(db, profile, app.id)
