"""T9 (spec funzioni prima del collaudo §2.8): vista Concorsi. Requisiti dei bandi confrontati con la scheda in
locale; PDF del bando caricato a mano e letto con le regole; «Leggi i requisiti con l'AI» solo con il testo del bando."""

import json
import uuid
from datetime import date, timedelta
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import AiCall, ProviderConnection, RoleSetting
from searchjob.core import clock
from searchjob.jobs import concorsi
from searchjob.jobs.models import Job, JobMatch
from searchjob.models import User
from searchjob.profiles import Sheet
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider
from tests.utils.docs import make_pdf

TODAY = date(2026, 12, 7)
BIRTH = "1995-03-01"
SHEET = Sheet.model_validate({
    "basics": {"name": "Giulia Ferrandi", "birthDate": BIRTH, "citizenship": "Utopiana"},
    "albi": [{"nome": "Albo dei Periti Finti", "provincia": "Valdinera", "numero": "PF-4471"}],
    "education": [{"institution": "ITIS Finto", "studyType": "Diploma di perito industriale"}],
}).model_dump(mode="json", exclude_none=True)
BANDO = ("Requisiti: cittadinanza italiana o di uno degli Stati membri dell'Unione europea; età non superiore a 35 "
         "anni; iscrizione all'Albo dei Periti Finti.")


@pytest.fixture(autouse=True)
def _today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(clock, "today_rome", lambda now=None: TODAY)


def _profile(db: Session, sheet: dict[str, Any] | None = None) -> Profile:
    owner = db.exec(select(User)).first()
    profile = Profile(owner_id=owner.id, name=f"T9 concorsi {uuid.uuid4().hex[:12]}", sheet=sheet or {})  # type: ignore[union-attr]
    db.add(profile)
    db.commit()
    return profile


def _job(db: Session, profile: Profile, *, source: str = "inpa", days: int | None = 10, description: str = BANDO,
         title: str = "Concorso per 3 periti finti") -> Job:
    expires = (TODAY + timedelta(days=days)).isoformat() if days is not None else None
    job = Job(profile_id=profile.id, source=source,
              data={"title": title, "company": "Comune di Borgo Finto", "description": description,
                    "expires_at": expires, "url": "https://example.invalid/bando"})
    db.add(job)
    db.commit()
    return job


def _rows(db: Session, profile: Profile, **filters: Any) -> list[concorsi.ConcorsoRow]:
    return concorsi.list_concorsi(db, profile, concorsi.ConcorsiFilters(**filters))


def test_only_concorsi_with_checked_requirements(db: Session) -> None:
    profile = _profile(db, SHEET)
    job = _job(db, profile)
    _job(db, profile, source="indeed")  # annuncio comune: non è un concorso
    rows = _rows(db, profile)
    assert [r.job_id for r in rows] == [job.id]
    states = {r.tipo: r.stato for r in rows[0].requisiti}
    # cittadinanza fuori dall'UE contro «UE»: da verificare (art. 38 D.Lgs. 165/2001), mai esclusa
    assert states == {"eta": "ok", "cittadinanza": "unknown", "albo": "ok"}
    assert rows[0].esito == "unknown" and rows[0].ente == "Comune di Borgo Finto"


def test_missing_requirement_wins(db: Session) -> None:
    profile = _profile(db, {**SHEET, "basics": {**SHEET["basics"], "birthDate": "1980-01-01"}})
    _job(db, profile)
    assert _rows(db, profile)[0].esito == "missing"


def test_empty_profile_everything_not_verifiable(db: Session) -> None:
    profile = _profile(db)
    _job(db, profile)
    row = _rows(db, profile)[0]
    assert {r.stato for r in row.requisiti} == {"unknown"} and row.esito == "unknown"


def test_no_requirements_is_unknown_and_can_ask_the_ai(db: Session) -> None:
    profile = _profile(db, SHEET)
    _job(db, profile, description="Selezione pubblica per tecnici finti presso gli uffici comunali. " * 3)
    row = _rows(db, profile)[0]
    assert row.requisiti == [] and row.esito == "unknown" and row.ai_possibile


def test_inpa_page_without_text_asks_for_the_pdf_not_the_ai(db: Session) -> None:
    """La pagina di inPA spesso dice solo «dettagli sul sito»: all'AI non c'è nulla da leggere, serve il PDF."""
    profile = _profile(db, SHEET)
    _job(db, profile, description="Bando su inPA: dettagli sul sito inPA.")
    row = _rows(db, profile)[0]
    assert row.requisiti == [] and not row.ai_possibile and not row.pdf


def test_filters_deadline_and_outcome(db: Session) -> None:
    profile = _profile(db, SHEET)
    soon = _job(db, profile, days=3)
    later = _job(db, profile, days=20)
    _job(db, profile, days=-1)  # scaduto
    no_date = _job(db, profile, days=None)
    assert {r.job_id for r in _rows(db, profile)} == {soon.id, later.id, no_date.id}
    assert [r.job_id for r in _rows(db, profile, scadenza="7")] == [soon.id]
    assert len(_rows(db, profile, scadenza="tutte")) == 4
    assert _rows(db, profile, esito="ok") == []
    assert len(_rows(db, profile, esito="unknown")) == 3


def test_discarded_hidden_and_followed_marked(db: Session) -> None:
    profile = _profile(db, SHEET)
    gone, kept = _job(db, profile), _job(db, profile)
    db.add(JobMatch(job_id=gone.id, profile_id=profile.id, score=50, status="scartato"))
    db.add(JobMatch(job_id=kept.id, profile_id=profile.id, score=50, status="salvato"))
    db.commit()
    rows = _rows(db, profile)
    assert [(r.job_id, r.seguito, r.valutato) for r in rows] == [(kept.id, True, True)]


def test_pdf_read_with_rules_and_saved(db: Session) -> None:
    profile = _profile(db, SHEET)
    job = _job(db, profile, description="Bando su inPA: dettagli sul sito inPA.")
    pdf = make_pdf(["Requisiti di ammissione:", "diploma di perito industriale;", "eta non superiore a 30 anni."])
    row = concorsi.read_pdf(db, profile, job.id, pdf)
    assert {(r.tipo, r.fonte) for r in row.requisiti} == {("titolo", "pdf"), ("eta", "pdf")}
    assert row.esito == "missing" and row.pdf  # 31 anni contro 30
    db.expire_all()
    again = _rows(db, profile)[0]  # salvato: non si ricalcola dal PDF
    assert {r.tipo for r in again.requisiti} == {"titolo", "eta"}


def test_age_checked_at_the_deadline(db: Session) -> None:
    """Il limite vale alla scadenza del bando: chi compie gli anni prima della scadenza lo supera."""
    birth = (TODAY.replace(year=TODAY.year - 35) + timedelta(days=5)).isoformat()  # 35 anni tra 5 giorni
    profile = _profile(db, {"basics": {"birthDate": birth}})
    _job(db, profile, days=10, description="Età non superiore a 34 anni.")
    _job(db, profile, days=None, description="Età massima 34 anni, senza scadenza: vale oggi.")
    states = sorted(r.requisiti[0].stato for r in _rows(db, profile))
    assert states == ["missing", "ok"]


def test_new_pdf_resets_the_ai_reading(db: Session) -> None:
    profile = _profile(db, SHEET)
    job = _job(db, profile, description="Bando su inPA: dettagli sul sito inPA.")
    job.data = {**job.data, "concorso": {"requisiti_ai": [{"tipo": "titolo", "valore": "laurea"}]}}
    db.add(job)
    db.commit()
    row = concorsi.read_pdf(db, profile, job.id, make_pdf(["Requisito: diploma di perito industriale."]))
    assert [(r.tipo, r.fonte) for r in row.requisiti] == [("titolo", "pdf")] and not row.ai_letto


@pytest.mark.parametrize("data", [b"non un pdf", make_pdf([])])
def test_unreadable_pdf_gives_a_message(db: Session, data: bytes) -> None:
    profile = _profile(db, SHEET)
    job = _job(db, profile)
    with pytest.raises(concorsi.ConcorsoError, match="PDF"):
        concorsi.read_pdf(db, profile, job.id, data)


def test_other_profile_job_not_found(db: Session) -> None:
    profile, other = _profile(db, SHEET), _profile(db)
    job = _job(db, other)
    with pytest.raises(LookupError):
        concorsi.read_pdf(db, profile, job.id, make_pdf(["diploma"]))
    with pytest.raises(LookupError):
        concorsi.read_with_ai(db, profile, job.id)


@pytest.fixture()
def cloud(monkeypatch: pytest.MonkeyPatch, db: Session) -> FakeProvider:
    for table in (AiCall, RoleSetting, ProviderConnection):
        db.exec(delete(table))  # type: ignore[call-overload]
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    fake = FakeProvider([json.dumps({"postings": [], "requisiti": [
        {"tipo": "titolo", "valore": "laurea"}, {"tipo": "patente", "valore": " "}]})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    return fake


def test_read_with_ai_sends_only_the_bando_and_compares_locally(db: Session, cloud: FakeProvider) -> None:
    profile = _profile(db, SHEET)
    job = _job(db, profile, description="Bando per periti finti. " * 10)
    row = concorsi.read_with_ai(db, profile, job.id)
    assert [(r.tipo, r.valore, r.fonte, r.stato) for r in row.requisiti] == [("titolo", "laurea", "ai", "missing")]
    sent = cloud.sent_text()
    assert "Bando per periti finti" in sent
    for value in (BIRTH, "01/03/1995", "Utopiana", "PF-4471", "Valdinera", "Giulia", "perito industriale"):
        assert value not in sent, value  # né la scheda né la data di nascita: solo il testo del bando
    concorsi.read_with_ai(db, profile, job.id)  # già letto: niente seconda chiamata
    assert len(cloud.calls) == 1


def test_read_with_ai_uses_the_pdf_text(db: Session, cloud: FakeProvider) -> None:
    profile = _profile(db, SHEET)
    job = _job(db, profile, description="Bando su inPA: dettagli sul sito inPA.")
    concorsi.read_pdf(db, profile, job.id, make_pdf(["Allegato A del bando per tecnici finti."] * 4))
    concorsi.read_with_ai(db, profile, job.id)
    assert "Allegato A del bando per tecnici finti" in cloud.sent_text()


def test_read_with_ai_needs_some_text(db: Session, cloud: FakeProvider) -> None:
    profile = _profile(db, SHEET)
    job = _job(db, profile, description="Breve.")
    with pytest.raises(concorsi.ConcorsoError, match="PDF"):
        concorsi.read_with_ai(db, profile, job.id)
    assert cloud.calls == []


def test_rows_never_carry_the_birth_date_nor_the_age(db: Session) -> None:
    """Spec §2.8: nessun payload della vista Concorsi contiene la data di nascita (né l'età, che la rivela)."""
    profile = _profile(db, SHEET)
    _job(db, profile)
    text = json.dumps([r.model_dump(mode="json") for r in _rows(db, profile)])
    for value in (BIRTH, "1995", '"31"', "Utopiana", "PF-4471"):
        assert value not in text, value


def test_read_with_ai_masks_the_officials_and_cleans_the_title(db: Session, cloud: FakeProvider) -> None:
    profile = _profile(db, SHEET)
    description = ("Bando per periti finti. " * 5 + "\nResponsabile del procedimento: Dott. Ermanno Quaglietti\n"
                   "RUP - Ing. Ottavia Brandimarte\nResponsabile del procedimento amministrativo: Ufficio Personale Finto.")
    job = _job(db, profile, description=description, title="Concorso per periti​ finti")
    concorsi.read_with_ai(db, profile, job.id)
    sent = cloud.sent_text()
    for value in ("Quaglietti", "Brandimarte", "​", "\\u200b"):
        assert value not in sent, value
    assert "[referente]" in sent and "Ufficio Personale Finto" in sent
    assert "Concorso per periti finti" in sent
