"""B14: con due caselle email dello stesso utente, risposte, solleciti, spontanee e rubrica usano quella del profilo."""

import uuid
from datetime import date

import pytest
from sqlmodel import Session, delete, select

from searchjob.applications import mailer as mailer_mod
from searchjob.applications.accounts import pick_account
from searchjob.applications.models import MailAccount
from searchjob.companies.models import Outreach
from searchjob.contacts.models import Contact
from searchjob.core.vault import vault
from searchjob.mail import replies
from searchjob.models import User
from searchjob.profiles.models import Profile

OTHER, OWN = "prima@finta.it", "seconda@finta.it"


class _Spy:
    def __init__(self) -> None:
        self.used: list[str] = []

    def send(self, account, password, to, subject, body, attachments) -> None:  # type: ignore[no-untyped-def]
        self.used.append(account.address)


@pytest.fixture()
def env(db: Session, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    vault.reset()
    vault.setup("password-test")
    db.exec(delete(MailAccount))  # type: ignore[call-overload]
    owner = db.exec(select(User)).first()
    assert owner is not None
    profile = Profile(owner_id=owner.id, name=f"Caselle {uuid.uuid4().hex[:12]}", contacts={"email": OWN})
    db.add(profile)
    db.commit()
    for address in (OTHER, OWN):
        db.add(MailAccount(address=address, smtp_host="smtp.finta.it", owner_id=owner.id))
        db.commit()
        vault.put_secret(f"smtp:{address}", "password-finta")
    spy = _Spy()
    monkeypatch.setattr(mailer_mod, "mailer", spy)
    return {"db": db, "profile": profile, "spy": spy}


def test_pick_account_prefers_profile_email(env) -> None:  # type: ignore[no-untyped-def]
    assert pick_account(env["db"], env["profile"]).address == OWN  # type: ignore[union-attr]


def test_pick_account_falls_back_and_empty_profile(env) -> None:  # type: ignore[no-untyped-def]
    empty = Profile(owner_id=env["profile"].owner_id, name="Vuoto")  # mai salvato: niente scritture aperte
    assert pick_account(env["db"], empty) is not None


def test_replies_read_profile_inbox(env, monkeypatch: pytest.MonkeyPatch) -> None:  # type: ignore[no-untyped-def]
    read: list[str] = []

    def fake_inbox(account: MailAccount, password: str, since: date) -> list:
        read.append(account.address)
        return []

    monkeypatch.setattr(replies, "fetch_inbox", fake_inbox)
    replies._last_read.pop(env["profile"].id, None)
    replies.process_replies(env["db"], env["profile"])
    assert read == [OWN]


def test_contact_email_from_profile_inbox(env) -> None:  # type: ignore[no-untyped-def]
    from searchjob.contacts.actions import send_email

    contact = Contact(profile_id=env["profile"].id, email="hr@azienda-finta.it")
    env["db"].add(contact)
    env["db"].commit()
    send_email(env["db"], env["profile"], contact, "Oggetto", "Testo")
    assert env["spy"].used == [OWN]


def test_spontaneous_from_profile_inbox(env) -> None:  # type: ignore[no-untyped-def]
    from searchjob.companies.outreach import default_send

    item = Outreach(company_id=uuid.uuid4(), profile_id=env["profile"].id, letter="Lettera")
    default_send(env["db"], env["profile"], item, "hr@azienda-finta.it")
    assert env["spy"].used == [OWN]


def test_followup_from_profile_inbox(env) -> None:  # type: ignore[no-untyped-def]
    from searchjob.applications.followup import send_followup
    from searchjob.applications.models import Application
    from searchjob.jobs.models import Job

    db = env["db"]
    job = Job(profile_id=env["profile"].id, data={"title": "Magazziniere", "apply_email": "hr@azienda-finta.it"})
    db.add(job)
    db.commit()
    app = Application(profile_id=env["profile"].id, job_id=job.id, status="inviata")
    db.add(app)
    db.commit()
    send_followup(db, app, "Vi scrivo per sapere se la mia candidatura è ancora in valutazione.")
    assert env["spy"].used == [OWN]
