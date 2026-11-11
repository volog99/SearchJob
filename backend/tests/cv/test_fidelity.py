import json

import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.cv.fidelity import FidelityError, check_fidelity
from searchjob.cv.tailor import tailor_sheet
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.profiles.sheet import Sheet
from tests.fakes.fake_provider import FakeProvider

MASTER = Sheet.model_validate({
    "basics": {"name": "Marco Bianchi"},
    "work": [{"name": "Logistica Nord S.r.l.", "position": "Carrellista", "startDate": "2022-03"},
             {"name": "Distribuzione Orobica", "position": "Magazziniere", "startDate": "2019-05", "endDate": "2021-08"}],
    "skills": [{"name": "Gestione WMS"}, {"name": "Picking"}, {"name": "Inventario"}],
    "patenti": [{"categorie": ["B"]}], "attestati": [{"nome": "Conduzione carrelli elevatori"}]})


def test_invented_company_flagged() -> None:
    data = MASTER.model_dump(mode="json")
    data["work"].append({"name": "Amazon Italia", "position": "Team leader", "startDate": "2018-01"})
    kinds = {v.kind for v in check_fidelity(MASTER, Sheet.model_validate(data))}
    assert "azienda" in kinds


def test_reordered_skills_ok() -> None:
    data = MASTER.model_dump(mode="json")
    data["skills"] = list(reversed(data["skills"]))
    assert check_fidelity(MASTER, Sheet.model_validate(data)) == []


def test_invented_certificate_in_text_flagged() -> None:
    violations = check_fidelity(MASTER, "Ho la patente C e la certificazione HACCP, con 12 anni di esperienza.")
    kinds = {v.kind for v in violations}
    assert {"patente", "certificazione", "anni"} <= kinds


def test_true_text_passes() -> None:
    assert check_fidelity(MASTER, "Carrellista con patente B e attestato di conduzione carrelli elevatori, 6 anni di esperienza.") == []


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name="T", sheet=MASTER.model_dump(mode="json"))  # type: ignore[union-attr]
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _fake(monkeypatch: pytest.MonkeyPatch, answer: dict) -> None:
    fake = FakeProvider([json.dumps(answer)] * 4)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)


def test_changed_dates_restored(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch, {"label": "Carrellista esperto", "summary": "Carrellista con patentino.",
                        "skills_order": ["Picking", "Gestione WMS"], "highlights": {"0": ["Movimentazione merci"]}})
    tailored = tailor_sheet(db, profile, "Cercasi carrellista con esperienza di picking")
    assert [w.startDate for w in tailored.work] == ["2022-03", "2019-05"]
    assert [s.name for s in tailored.skills] == ["Picking", "Gestione WMS", "Inventario"]
    assert tailored.basics.label == "Carrellista esperto" and tailored.work[0].highlights == ["Movimentazione merci"]


def test_tailor_raises_on_violation(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch, {"label": "Carrellista", "summary": "Carrellista con 15 anni di esperienza e patente C.",
                        "skills_order": [], "highlights": {}})
    with pytest.raises(FidelityError) as exc:
        tailor_sheet(db, profile, "annuncio")
    assert exc.value.violations


def test_job_text_cleaned_before_ai(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    """Il testo dell'annuncio arriva al Redattore ripulito (analisi S2)."""
    from tests.fakes.hostile import HOSTILE, leaks

    fake = FakeProvider([json.dumps({"label": "Carrellista", "summary": "Carrellista.", "skills_order": [],
                                     "highlights": {}})] * 4)
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    tailor_sheet(db, profile, HOSTILE)
    assert fake.calls and leaks(fake.calls) == []
