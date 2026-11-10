"""I punti in cui l'app scopre un errore lo registrano con tipo e livello giusti (spec Errori agenti §3.1, §9)."""

import json

import pytest
from sqlmodel import Session, delete, select

from searchjob.agent_errors.models import AgentError
from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.forms.fields import FormField, plan_fill
from searchjob.applications.letter import write_letter
from searchjob.cv.fidelity import FidelityError
from searchjob.jobs.models import JobPosting
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {"name": "Marco Bianchi", "email": "marco.bianchi@esempio.it"}, "patenti": [{"categorie": ["B"]}],
         "work": [{"name": "Logistica Nord", "position": "Carrellista", "startDate": "2022-03"}]}


@pytest.fixture()
def profile(db: Session) -> Profile:
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="Marco", sheet=SHEET)  # type: ignore[union-attr]
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def test_unfaithful_letter_recorded_as_grave(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeProvider([json.dumps({"paragraphs": ["Gentili responsabili,", "Ho la patente C e 20 anni di "
                                                    "esperienza. Marco Bianchi"]})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    with pytest.raises(FidelityError):
        write_letter(db, profile, JobPosting(title="Carrellista", company="Ditta"))
    err = db.exec(select(AgentError)).one()
    assert (err.role, err.kind, err.severity, err.count) == ("copywriter", "bozza_non_fedele", "grave", 1)
    assert err.samples[0].startswith("Lettera:") and "Bianchi" not in err.samples[0]


def test_current_salary_field_recorded_as_critico(db: Session, profile: Profile) -> None:
    field = FormField(ref="e1", role="textbox", label="RAL attuale", required=True)
    plan_fill(db, profile, [field])
    plan_fill(db, profile, [field])
    err = db.exec(select(AgentError)).one()
    assert (err.kind, err.severity, err.role, err.count) == ("domanda_vietata", "critico", "sconosciuto", 2)
    assert err.samples == ["Campo del modulo sulla RAL attuale"] * 2


def test_samples_keep_only_violation_kinds_without_user_data() -> None:
    from searchjob.agent_errors.service import describe
    from searchjob.cv.fidelity import Violation

    text = describe([Violation("azienda", "Azienda «Logistica Nord» non presente nella scheda"),
                     Violation("ruolo", "Ruolo «Carrellista» presso «Logistica Nord» diverso dalla scheda"),
                     Violation("azienda", "Azienda «Ditta Due» non presente nella scheda"), "testo libero Bianchi"])
    assert text == "azienda, ruolo, altro"


def test_form_label_with_company_name_not_stored(db: Session, profile: Profile) -> None:
    plan_fill(db, profile, [FormField(ref="e1", role="textbox", label="RAL attuale in Logistica Nord", required=True)])
    err = db.exec(select(AgentError)).one()
    assert all("Logistica" not in s for s in err.samples)
