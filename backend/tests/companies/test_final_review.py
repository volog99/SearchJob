"""Correzioni della revisione finale della Fase 5 (coda delle candidature spontanee)."""

from datetime import timedelta

from sqlmodel import Session, select

from searchjob.applications.followup import due_followups
from searchjob.applications.models import Application
from searchjob.companies.exclusions import excluded
from searchjob.companies.models import Company, CompanyBlock, CompanyContact, Outreach
from searchjob.companies.outreach import _email, enqueue, handle_reply, send_due
from searchjob.mail.imap import AlertMessage
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings

from .test_outreach import NOW, _companies, _Sender, profile  # noqa: F401 - fixture condivisa


def _contacts(db: Session, company: Company, *values: str) -> None:
    for v in values:
        db.add(CompanyContact(company_id=company.id, kind="email", value=v))
    db.commit()


def test_email_only_on_company_domain_and_generic(db: Session, profile: Profile) -> None:  # noqa: F811
    [c] = _companies(db, profile, 1, email=False)
    d = c.domain
    _contacts(db, c, f"ditta@pec.{d}", "amministrazione@legalmail.it", f"mario.rossi@{d}", "web@agenzia.it",
              f"info@{d}")
    assert _email(db, c) == f"info@{d}"
    _contacts(db, c, f"lavoraconnoi@{d}")
    assert _email(db, c) == f"lavoraconnoi@{d}"
    [other] = _companies(db, profile, 1, email=False)
    _contacts(db, other, f"x@pec.{other.domain}", f"giulia.bianchi@{other.domain}", "dpo@studio.it")
    assert _email(db, other) is None  # solo PEC e persone: contatto a mano


def test_late_items_are_spread_not_sent_together(db: Session, profile: Profile) -> None:  # noqa: F811
    enqueue(db, profile, [c.id for c in _companies(db, profile, 3)], "C", now=NOW)
    later = NOW + timedelta(hours=10)  # PC spento: tutti in ritardo
    assert send_due(db, later, send=_Sender()) == 1
    rest = db.exec(select(Outreach).where(Outreach.profile_id == profile.id, Outreach.status == "queued")).all()
    assert len(rest) == 2 and all(o.scheduled_time > later for o in rest)
    assert len({o.scheduled_time for o in rest}) == 2


def test_daily_cap_uses_italian_day(db: Session, profile: Profile) -> None:  # noqa: F811
    update_settings(db, {"spont_daily_cap": 1})
    evening = NOW.replace(hour=22, minute=0)  # 23:00 in Italia, 9 novembre
    enqueue(db, profile, [c.id for c in _companies(db, profile, 2)], "C", now=evening - timedelta(hours=1))
    assert send_due(db, evening, send=_Sender()) == 1
    for o in db.exec(select(Outreach).where(Outreach.status == "queued")):
        o.scheduled_time = evening
        db.add(o)
    db.commit()
    assert send_due(db, evening + timedelta(minutes=90), send=_Sender()) == 1  # 00:30 del 10 in Italia


def test_spontaneous_send_does_not_block_recontact_forever(db: Session, profile: Profile) -> None:  # noqa: F811
    [c] = _companies(db, profile, 1)
    enqueue(db, profile, [c.id], "C", now=NOW)
    send_due(db, NOW + timedelta(hours=1), send=_Sender())
    assert excluded(db, profile, c, now=NOW + timedelta(days=30)) is not None
    assert excluded(db, profile, c, now=NOW + timedelta(days=200)) is None


def _sent(db: Session, profile: Profile, *addresses: str) -> list[Outreach]:  # noqa: F811
    items = []
    for addr in addresses:
        [c] = _companies(db, profile, 1, email=False)
        _contacts(db, c, f"info@{c.domain}")
        [item] = enqueue(db, profile, [c.id], "C", now=NOW)
        item.recipient = addr  # piccola impresa con casella webmail
        db.add(item)
        db.commit()
        send_due(db, NOW + timedelta(hours=1), send=_Sender())
        db.refresh(item)
        items.append(item)
    return items


def test_bounce_and_stop_close_the_application(db: Session, profile: Profile) -> None:  # noqa: F811
    bounced, stopped = _sent(db, profile, "a@ditta-uno.it", "b@ditta-due.it")
    handle_reply(db, profile, AlertMessage(sender="MAILER-DAEMON@posta.it", subject="Undelivered Mail", html="",
                                           text=f"failed: {bounced.recipient}", date=None))
    handle_reply(db, profile, AlertMessage(sender=f"<{stopped.recipient}>", subject="Re: candidatura", html="",
                                           text="Vi preghiamo di non contattarci più", date=None))
    apps = db.exec(select(Application).where(Application.profile_id == profile.id)).all()
    assert {a.status for a in apps} == {"ritirata", "rifiutata"}
    assert not [a for a in due_followups(db, NOW + timedelta(days=30)) if a.profile_id == profile.id]


def test_stop_matches_exact_address_on_webmail(db: Session, profile: Profile) -> None:  # noqa: F811
    first, second = _sent(db, profile, "pizzeria.uno@gmail.com", "bar.due@gmail.com")
    news = AlertMessage(sender="promo@gmail.com", subject="Novità", html="<a>unsubscribe</a>",
                        text="Clicca qui per unsubscribe", date=None)
    assert handle_reply(db, profile, news) is None
    reply = AlertMessage(sender="Bar Due <bar.due@gmail.com>", subject="Re: candidatura", html="",
                         text="Non contattateci più, grazie.\n\n> Gentile azienda, vi scrivo", date=None)
    assert handle_reply(db, profile, reply) == "non_contattare"
    blocked = {b.company_id for b in db.exec(select(CompanyBlock))}
    assert second.company_id in blocked and first.company_id not in blocked


def test_stop_word_only_in_quote_is_ignored(db: Session, profile: Profile) -> None:  # noqa: F811
    [item] = _sent(db, profile, "hr@ditta-tre.it")
    reply = AlertMessage(sender="<hr@ditta-tre.it>", subject="Re: candidatura", html="",
                         text="Grazie, la chiamiamo domani.\n> Se preferite non contattarmi più, rispondete", date=None)
    assert handle_reply(db, profile, reply) is None


def test_spontaneous_send_and_bounce_reach_contacts(db: Session, profile: Profile) -> None:  # noqa: F811
    from searchjob.contacts.models import Contact, ContactEvent

    [item] = _sent(db, profile, "info@ditta-quattro.it")
    contact = db.exec(select(Contact).where(Contact.profile_id == profile.id,
                                            Contact.email == "info@ditta-quattro.it")).one()
    assert db.exec(select(ContactEvent).where(ContactEvent.contact_id == contact.id)).one().kind == "email_inviata"
    handle_reply(db, profile, AlertMessage(sender="MAILER-DAEMON@posta.it", subject="Undelivered Mail", html="",
                                           text=f"failed: {item.recipient}", date=None))
    db.refresh(contact)
    assert contact.email_bounced
