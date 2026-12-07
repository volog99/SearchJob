"""Canale della candidatura (spec dell'invio automatico §4.2): il canale indicato dall'annuncio vince, il referente
solo con un legame esplicito, «a mano» per i portali spenti, l'accesso SSO e gli ATS con account."""

import uuid

import pytest
from sqlmodel import Session

from searchjob import jobs
from searchjob.applications import channel, gate
from searchjob.jobs.models import JobContact, JobPosting
from searchjob.settings.models import AppSettings

JOB = uuid.uuid4()


@pytest.fixture()
def engine_on(db: Session, monkeypatch):  # type: ignore[no-untyped-def]
    """L'invio automatico come sarà dopo I11: tutti i pezzi registrati e «Da solo» acceso."""
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES)
    row = db.get(AppSettings, 1) or AppSettings(id=1)
    row.auto_apply = True
    db.add(row)
    db.commit()
    yield db
    row.auto_apply = False
    db.add(row)
    db.commit()


def _person(name: str = "Giulia Rossi", email: str | None = "giulia.rossi@ditta-finta.example") -> JobContact:
    return JobContact(job_id=JOB, kind="person", value=name, person_email=email)


def _form(url: str = "https://lavora.ditta-finta.example/candidati") -> JobPosting:
    return JobPosting(title="Magazziniere", company="Ditta Finta", apply_channel="form", apply_url=url)


def _email(address: str = "selezione@ditta-finta.example") -> JobPosting:
    return JobPosting(title="Magazziniere", company="Ditta Finta", apply_channel="email", apply_email=address)


@pytest.mark.parametrize("auto", [True, False])
def test_the_channel_of_the_posting_wins(engine_on: Session, auto: bool) -> None:
    db = engine_on
    assert channel.choose_channel(db, _form(), [_person()], auto=auto) == "modulo"
    assert channel.choose_channel(db, _email(), [_person()], auto=auto) == "email_annuncio"
    assert channel.choose_channel(db, _email(), [], auto=auto) == "email_annuncio"


def test_referent_only_with_an_explicit_link(engine_on: Session) -> None:
    db = engine_on
    open_posting = JobPosting(title="Magazziniere", company="Ditta Finta")  # nessun canale indicato
    assert channel.choose_channel(db, open_posting, [_person()], auto=True) == "email_referente"
    # l'email dell'annuncio è proprio quella del referente: si scrive a lui
    assert channel.choose_channel(db, _email("giulia.rossi@ditta-finta.example"), [_person()],
                                  auto=True) == "email_referente"
    # falsi positivi: nome senza email legata, email senza nome, email di un'altra riga
    loose = [_person(email=None), JobContact(job_id=JOB, kind="email", value="giulia.rossi@ditta-finta.example")]
    assert channel.choose_channel(db, open_posting, loose, auto=True) == "a_mano"
    assert channel.choose_channel(db, open_posting, [JobContact(job_id=JOB, kind="phone", value="+390000000000")],
                                  auto=True) == "a_mano"


@pytest.mark.parametrize("url", [
    "https://ditta.wd3.myworkdayjobs.com/it-IT/careers/job/123",  # ATS con account (Workday)
    "https://accounts.google.com/o/oauth2/auth?client_id=x",  # accesso SSO
    "https://login.microsoftonline.com/common/oauth2",
    "https://www.linkedin.com/jobs/view/123",  # portale spento
    "https://it.indeed.com/viewjob?jk=1",  # portale dei termini d'uso
    "https://www.infojobs.it/offerta/1",  # portale chiuso
])
def test_form_on_a_site_by_hand(engine_on: Session, url: str) -> None:
    assert channel.choose_channel(engine_on, _form(url), [], auto=True) == "a_mano"
    assert jobs.apply_by_hand(url)  # il motivo, per il capo


@pytest.mark.parametrize("url", [
    "https://lavora.ditta-finta.example/candidati",
    "https://workdayfinta.example/candidati",  # falso positivo: il nome contiene «workday» ma non è Workday
    "https://notlinkedin.com/jobs/1",
])
def test_ordinary_sites_are_not_by_hand(url: str) -> None:
    assert jobs.apply_by_hand(url) is None


def test_without_channel_or_data_is_by_hand(engine_on: Session) -> None:
    db = engine_on
    assert channel.choose_channel(db, JobPosting(), [], auto=True) == "a_mano"
    assert channel.choose_channel(db, JobPosting(apply_channel="form"), [], auto=True) == "a_mano"  # senza link
    assert channel.choose_channel(db, JobPosting(apply_channel="email"), [], auto=True) == "a_mano"  # senza email
    assert channel.choose_channel(db, JobPosting(apply_channel="portale", apply_url="https://x.example/a"), [],
                                  auto=True) == "a_mano"


def test_auto_send_off_never_sends_by_itself(db: Session, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Interruttore spento (§6.3): da solo nulla parte, nemmeno l'email dell'annuncio; il clic del capo resta."""
    monkeypatch.setattr(gate, "REGISTERED_PIECES", gate.REQUIRED_PIECES - {"accensione"})
    open_posting = JobPosting(title="Magazziniere", company="Ditta Finta")
    for posting, contacts in ((_form(), []), (_email(), []), (open_posting, [_person()])):
        assert channel.choose_channel(db, posting, contacts, auto=True) == "a_mano"
    assert channel.choose_channel(db, _email(), [], auto=False) == "email_annuncio"
