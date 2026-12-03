import json
import uuid
from types import SimpleNamespace

import httpx
import pytest
from sqlmodel import Session, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.companies import letter as letter_mod
from searchjob.companies.exclusions import save_companies
from searchjob.companies.letter import FOOTER, prepare_letter, sector_template
from searchjob.companies.models import Company, CompanyCandidate
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider

SHEET = {"basics": {"name": "Mario Finto"},
         "work": [{"name": "Ditta Vecchia", "position": "Magazziniere", "startDate": "2018-01",
                   "highlights": ["Gestivo le spedizioni"]}],
         "skills": [{"name": "Muletto"}]}
HOME = ('<html><body><h1>Logistica Rossi</h1><p>Dal 1990 gestiamo magazzini conto terzi per il Nord Italia.</p>'
        '<a href="/chi-siamo">Chi siamo</a></body></html>')
ABOUT = ("<html><body><p>Siamo 40 persone. Responsabile HR: Giulia Bianchi, giulia.bianchi@logisticarossi.it, "
         "tel. 035 123456.</p></body></html>")
GOOD = {"paragraphs": ["Buongiorno, sono un magazziniere con esperienza nelle spedizioni e nell'uso del muletto.",
                       "Ho visto che gestite magazzini conto terzi: mi piacerebbe contribuire al vostro lavoro."]}


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Lett {uuid.uuid4().hex[:12]}", sheet=SHEET)
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _company(db: Session, profile: Profile, domain: str | None) -> Company:
    [c] = save_companies(db, profile, [CompanyCandidate(name="Logistica Rossi S.r.l.", domain=domain,
                                                        sector="logistica", found_by=["web"])])
    return c


@pytest.fixture
def no_cv(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    made: list[str] = []

    def fake_cv(session, profile, sector_text):  # noqa: ANN001, ANN202
        made.append(sector_text)
        return SimpleNamespace(pdf_document_id=uuid.uuid4())

    monkeypatch.setattr(letter_mod, "_sector_cv", fake_cv)
    return made


def _fake(monkeypatch: pytest.MonkeyPatch, answer: dict) -> FakeProvider:
    fake = FakeProvider([json.dumps(answer)])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def test_letter_with_site(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch, no_cv: list[str]) -> None:
    fake = _fake(monkeypatch, GOOD)
    pages = {"https://logisticarossi.it/": HOME, "https://logisticarossi.it/chi-siamo": ABOUT}
    result = prepare_letter(db, profile, _company(db, profile, "logisticarossi.it"), fetch=lambda u: pages.get(u, ""))
    assert result.fidelity_ok and result.cv_document_id
    assert result.text.endswith(FOOTER)
    sent = json.loads(fake.calls[0]["messages"][-1]["content"])
    assert "magazzini conto terzi" in sent["sito"]
    assert sent["modello"] == sector_template("logistica")
    payload = json.dumps(fake.calls)
    assert "Giulia Bianchi" not in payload and "giulia.bianchi" not in payload and "035 123456" not in payload
    assert no_cv  # CV adattato al settore


def test_letter_without_site_uses_template_only(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch,
                                                no_cv: list[str]) -> None:
    fake = _fake(monkeypatch, GOOD)
    result = prepare_letter(db, profile, _company(db, profile, None), fetch=lambda u: pytest.fail("nessun sito"))
    assert result.fidelity_ok and result.text.endswith(FOOTER)
    assert json.loads(fake.calls[0]["messages"][-1]["content"])["sito"] is None


def test_unreachable_site_does_not_block_letter(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch,
                                                no_cv: list[str]) -> None:
    """Sito irraggiungibile (rete assente, DNS, timeout): lettera senza sito, mai un 500."""
    fake = _fake(monkeypatch, GOOD)

    def down(url: str) -> str:
        raise httpx.ConnectError("rifiutata")

    result = prepare_letter(db, profile, _company(db, profile, "logisticarossi.it"), fetch=down)
    assert result.fidelity_ok and result.text.endswith(FOOTER)
    assert json.loads(fake.calls[0]["messages"][-1]["content"])["sito"] is None


def test_fidelity_failure_blocks(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch,
                                 no_cv: list[str]) -> None:
    _fake(monkeypatch, {"paragraphs": ["Ho 15 anni di esperienza e la patente CE.", "Sono disponibile da subito."]})
    result = prepare_letter(db, profile, _company(db, profile, None), fetch=lambda u: "")
    assert not result.fidelity_ok and "Serve intervento" in result.reason
    assert result.cv_document_id is None and no_cv == []  # niente CV né invio


def test_templates_exist_for_six_sectors() -> None:
    for key in ("logistica", "ristorazione", "commercio", "produzione", "ufficio", "sanita"):
        assert len(sector_template(key)) > 100
    assert sector_template("inesistente") == sector_template("generico")
