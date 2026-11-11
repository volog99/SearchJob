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


def _with(label: str | None = None, highlights: list[str] | None = None, master: Sheet = MASTER) -> Sheet:
    data = master.model_dump(mode="json")
    if label is not None:
        data["basics"]["label"] = label
    if highlights is not None:
        data["work"][0]["highlights"] = highlights
    return Sheet.model_validate(data)


@pytest.mark.parametrize("label", ["Responsabile della logistica", "Team leader di magazzino", "Store manager"])
def test_inflated_title_flagged(label: str) -> None:
    """B10: un titolo che non somiglia a nessuna posizione della scheda non passa."""
    assert "titolo" in {v.kind for v in check_fidelity(MASTER, _with(label=label))}


@pytest.mark.parametrize("label", ["Carrellista esperto", "Carrellista", "Magazziniere", "Carrellista e magazziniere"])
def test_legit_title_passes(label: str) -> None:
    assert check_fidelity(MASTER, _with(label=label)) == []


def test_title_kept_from_master_passes() -> None:
    master = Sheet.model_validate({"basics": {"label": "Operatore logistico"}})
    assert check_fidelity(master, _with(label="Operatore logistico", master=master)) == []


def test_title_on_empty_master_flagged() -> None:
    assert "titolo" in {v.kind for v in check_fidelity(Sheet(), _with(label="Direttore", master=Sheet()))}


def test_invented_number_in_highlights_flagged() -> None:
    """B10: i numeri dei punti riscritti devono comparire nella voce d'origine."""
    kinds = {v.kind for v in check_fidelity(MASTER, _with(highlights=["Coordinato 12 colleghi", "Ridotto i tempi del 30%"]))}
    assert "numeri" in kinds


def test_numbers_from_origin_entry_pass() -> None:
    master = Sheet.model_validate({**MASTER.model_dump(mode="json"), "work": [
        {"name": "Logistica Nord S.r.l.", "position": "Carrellista", "startDate": "2022-03",
         "highlights": ["Gestione di 3 linee di carico"]}]})
    assert check_fidelity(master, _with(highlights=["Seguite 3 linee di carico dal 2022"], master=master)) == []


def test_tailor_inflated_title_refused_and_recorded(db: Session, profile: Profile,
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.agent_errors.models import AgentError

    _fake(monkeypatch, {"label": "Direttore di stabilimento", "summary": "Carrellista.", "skills_order": [],
                        "highlights": {}})
    with pytest.raises(FidelityError):
        tailor_sheet(db, profile, "annuncio")
    row = db.exec(select(AgentError).where(AgentError.role == "redattore_cv", AgentError.kind == "cv_non_fedele")).one()
    assert any("titolo" in x for x in row.samples)


def test_tailor_empty_profile_ignores_ai_title(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """Profilo vuoto: nessun titolo da confrontare, il CV resta senza titolo invece di bloccarsi."""
    owner = db.exec(select(User)).first()
    empty = Profile(owner_id=owner.id, name="Vuoto", sheet={})  # type: ignore[union-attr]
    db.add(empty)
    db.commit()
    _fake(monkeypatch, {"label": "Magazziniere", "summary": "", "skills_order": [], "highlights": {}})
    assert tailor_sheet(db, empty, "annuncio").basics.label is None
