"""Trasparenza salariale, D.Lgs. 96/2026 (spec Annunci affidabili §5): mai la retribuzione attuale."""

import json
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.forms.fields import FormField, classify, plan_fill
from searchjob.applications.interview import prepare_interview
from searchjob.applications.models import Application
from searchjob.jobs.legal import current_salary_request, legal
from searchjob.jobs.models import Job, JobPosting
from searchjob.jobs.score import score_job
from searchjob.models import User
from searchjob.profiles.answers import upsert_answer
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider


def _f(label: str, kind: str = "text") -> FormField:
    return FormField(ref=f"e{abs(hash(label)) % 1000}", role="textbox", label=label, required=True, kind=kind)


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Trasp {uuid.uuid4().hex[:12]}",  # type: ignore[union-attr]
                preferences={"salary_min": 28000, "salary_unit": "ral"})
    db.add(p)
    db.commit()
    return p


@pytest.mark.parametrize("label", ["Retribuzione attuale", "RAL attuale (€)", "Qual è il tuo stipendio attuale?",
                                   "Current salary", "Ultima retribuzione percepita"])
def test_current_salary_never_filled(db: Session, profile: Profile, label: str) -> None:
    field = _f(label)
    assert classify(field) == "ral_attuale"
    upsert_answer(db, profile.id, label, "35000")  # anche se la banca risposte avesse un valore
    plan = plan_fill(db, profile, [field])
    assert field.ref not in plan.values and any("D.Lgs. 96/2026" in h for h in plan.human)
    assert classify(_f("RAL desiderata")) == "ral"  # la RAL desiderata resta compilabile


def test_email_request_detected_with_suggested_reply(profile: Profile) -> None:
    found = current_salary_request("Buongiorno, ci può indicare la sua retribuzione attuale e il preavviso?", profile)
    assert found and "D.Lgs. 96/2026" in found["avviso"] and "28.000" in found["risposta"]
    assert current_salary_request("Le confermiamo il colloquio di giovedì.", profile) is None
    empty = Profile(owner_id=profile.owner_id, name="Vuoto")
    assert "RAL desiderata" not in (current_salary_request("Qual è la sua RAL attuale?", empty) or {})["risposta"]


def test_interview_prep_has_salary_section(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    job = Job(profile_id=profile.id, data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    app = Application(profile_id=profile.id, job_id=job.id, status="colloquio")
    db.add(app)
    db.commit()
    fake = FakeProvider([json.dumps({"azienda": {"cosa_fa": None}, "domande": [], "punti_forti": [], "lacune": []})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    prep = prepare_interview(db, profile, app)
    section = prep.data["stipendio"]
    assert section["domande"] and "fascia" in " ".join(section["domande"]).lower() and "96/2026" in section["nota"]


def test_missing_salary_label(db: Session, profile: Profile) -> None:
    now = datetime(2026, 11, 9, tzinfo=UTC)
    without = score_job(profile, uuid.uuid4(), JobPosting(title="X"), ai_fit=60, pros=[], gaps=[], scam_flags=[], now=now)
    assert any(lbl["kind"] == "retribuzione" for lbl in without.labels)
    with_pay = score_job(profile, uuid.uuid4(), JobPosting(title="X", salary_min=1500), ai_fit=60, pros=[], gaps=[],
                         scam_flags=[], now=now)
    assert not any(lbl["kind"] == "retribuzione" for lbl in with_pay.labels)
    assert legal()["dlgs_96_2026"]["in_vigore_dal"] == "2026-06-07"
    assert isinstance(Any, object)


@pytest.mark.parametrize(("text", "asked"), [
    ("Il direttore generale attualmente è in ferie, la contatteremo", False),
    ("Offriamo una RAL in linea con l'attuale mercato", False),
    ("La sede centrale è attualmente chiusa per lavori", False),
    ("Ci può indicare la sua RAL attuale?", True),
    ("Le chiediamo di comunicarci la retribuzione attuale", True),
    ("Qual è il suo stipendio attuale", True),
])
def test_current_salary_question_needs_a_request(text: str, asked: bool) -> None:
    from searchjob.jobs.legal import asks_current_salary

    assert asks_current_salary(text) is asked
