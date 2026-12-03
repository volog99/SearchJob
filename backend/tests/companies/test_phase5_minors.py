"""Problemi minori rinviati della Fase 5: coda delle spontanee (tetto, errori imprevisti, duplicati, moduli)."""

import uuid
from datetime import timedelta

from sqlmodel import Session, select

from searchjob.companies import outreach as out_mod
from searchjob.companies.exclusions import save_companies
from searchjob.companies.letter import PreparedLetter
from searchjob.companies.manual_queue import manual_done
from searchjob.companies.models import CompanyCandidate, CompanyContact, Outreach
from searchjob.companies.outreach import enqueue, handle_reply, send_due
from searchjob.jobs.contacts import company_site_contacts
from searchjob.mail.imap import AlertMessage
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings

from .test_outreach import NOW, _companies, _Sender, profile  # noqa: F401 - fixture condivisa


def test_bounce_still_counts_toward_daily_cap(db: Session, profile: Profile) -> None:  # noqa: F811
    update_settings(db, {"spont_daily_cap": 1})
    items = enqueue(db, profile, [c.id for c in _companies(db, profile, 2)], "C", now=NOW)
    assert send_due(db, NOW + timedelta(hours=1), send=_Sender()) == 1
    [sent] = [i for i in items if (db.refresh(i) or i.status == "sent")]
    handle_reply(db, profile, AlertMessage(sender="MAILER-DAEMON@posta.it", subject="Undelivered Mail", html="",
                                           text=f"failed: {sent.recipient}", date=None))
    for o in db.exec(select(Outreach).where(Outreach.profile_id == profile.id, Outreach.status == "queued")):
        o.scheduled_time = NOW + timedelta(hours=1)
        db.add(o)
    db.commit()
    assert send_due(db, NOW + timedelta(hours=2), send=_Sender()) == 0  # il rimbalzo era comunque un invio


def test_manual_contact_does_not_use_cap(db: Session, profile: Profile) -> None:  # noqa: F811
    update_settings(db, {"spont_daily_cap": 1})
    [manual] = enqueue(db, profile, [c.id for c in _companies(db, profile, 1, email=False)], "C", now=NOW)
    manual_done(db, profile, manual.id, "contattata", now=NOW + timedelta(minutes=30))
    enqueue(db, profile, [c.id for c in _companies(db, profile, 1)], "C", now=NOW)
    assert send_due(db, NOW + timedelta(hours=1), send=_Sender()) == 1


def test_bounce_deletes_contacts_only_of_this_profile(db: Session, profile: Profile) -> None:  # noqa: F811
    [item] = enqueue(db, profile, [c.id for c in _companies(db, profile, 1)], "C", now=NOW)
    send_due(db, NOW + timedelta(hours=1), send=_Sender())
    db.refresh(item)
    owner = db.exec(select(User)).first()
    other = Profile(owner_id=owner.id, name=f"Altro {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add(other)
    db.commit()
    [theirs] = save_companies(db, other, [CompanyCandidate(name="Stessa", domain=item.recipient.split("@")[1],
                                                           found_by=["web"])])
    db.add(CompanyContact(company_id=theirs.id, kind="email", value=item.recipient))
    db.commit()
    handle_reply(db, profile, AlertMessage(sender="MAILER-DAEMON@posta.it", subject="Undelivered Mail", html="",
                                           text=f"failed: {item.recipient}", date=None))
    assert db.exec(select(CompanyContact).where(CompanyContact.company_id == theirs.id)).one()


def test_unexpected_error_requeues_instead_of_stuck(db: Session, profile: Profile) -> None:  # noqa: F811
    [item] = enqueue(db, profile, [c.id for c in _companies(db, profile, 1)], "C", now=NOW)

    def broken(*args: object) -> None:
        raise FileNotFoundError("CV sparito")

    send_due(db, NOW + timedelta(hours=1), send=broken)
    db.refresh(item)
    assert item.status == "requeued"
    update_settings(db, {"spont_paused_until": None})


def test_intervention_not_prepared_twice(db: Session, profile: Profile, monkeypatch) -> None:  # noqa: ANN001, F811
    monkeypatch.setattr(out_mod, "prepare_letter", lambda s, p, c: PreparedLetter("x", None, False, "non fedele"))
    [c] = _companies(db, profile, 1)
    assert [i.status for i in enqueue(db, profile, [c.id], "C", now=NOW)] == ["intervento"]
    assert enqueue(db, profile, [c.id], "C", now=NOW) == []  # niente seconda lettera (e token) per la stessa


def test_site_apply_form_is_kept() -> None:
    pages = {"https://ditta-modulo.it/": '<a href="/lavora-con-noi">Lavora con noi</a>',
             "https://ditta-modulo.it/lavora-con-noi": '<a href="/candidati">Candidati ora</a>'}
    found = company_site_contacts("ditta-modulo.it", fetch=lambda url: pages.get(url, ""))
    assert [c.value for c in found if c.kind == "form"] == ["https://ditta-modulo.it/candidati"]
