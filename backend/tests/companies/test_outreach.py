import threading
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlmodel import Session, delete, select

from searchjob.applications.models import Application
from searchjob.companies import outreach as out_mod
from searchjob.companies.exclusions import block, save_companies
from searchjob.companies.letter import PreparedLetter
from searchjob.companies.manual_queue import manual_done
from searchjob.companies.models import (
    CompanyBlock,
    CompanyCandidate,
    CompanyContact,
    Outreach,
)
from searchjob.companies.outreach import approve, enqueue, handle_reply, send_due
from searchjob.core.db import engine
from searchjob.insights.models import Experiment
from searchjob.mail.imap import AlertMessage
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings
from searchjob.settings.service import update_settings

NOW = datetime(2026, 11, 9, 10, 0, tzinfo=UTC)


@pytest.fixture
def profile(db: Session, monkeypatch: pytest.MonkeyPatch) -> Profile:
    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    db.exec(delete(Outreach))  # type: ignore[call-overload]  # coda condivisa tra i test (regola 37)
    db.exec(delete(Experiment))  # type: ignore[call-overload]  # nessuna fascia di invio attiva
    db.commit()
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Out {uuid.uuid4().hex[:12]}", sheet={"basics": {"name": "Mario Finto"}})
    db.add(p)
    db.commit()
    monkeypatch.setattr(out_mod, "prepare_letter", lambda session, profile, company: PreparedLetter(
        f"Lettera per {company.name}", uuid.uuid4(), True))
    return p


def _companies(db: Session, profile: Profile, n: int, *, email: bool = True) -> list:
    rows = save_companies(db, profile, [CompanyCandidate(name=f"Ditta {uuid.uuid4().hex[:12]}",
                                                         domain=f"d{uuid.uuid4().hex[:12]}.it", found_by=["web"])
                                        for _ in range(n)])
    for c in rows:
        if email:
            db.add(CompanyContact(company_id=c.id, kind="email", value=f"hr@{c.domain}"))
    db.commit()
    return rows


class _Sender:
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[str] = []
        self.fail = fail

    def __call__(self, session: Session, profile: Profile, outreach: Outreach, to: str) -> None:
        if self.fail:
            raise out_mod.SendError("SMTP: limite superato")
        self.sent.append(to)


def test_mode_c_queues_with_random_gaps(db: Session, profile: Profile) -> None:
    items = enqueue(db, profile, [c.id for c in _companies(db, profile, 3)], "C", now=NOW)
    assert [o.status for o in items] == ["queued"] * 3
    times = [o.scheduled_time for o in items]
    assert times == sorted(times) and len(set(times)) == 3


def test_mode_b_drafts_then_approve(db: Session, profile: Profile) -> None:
    items = enqueue(db, profile, [c.id for c in _companies(db, profile, 2)], "B", now=NOW)
    assert {o.status for o in items} == {"draft"}
    approve(db, profile, [items[0].id], now=NOW)
    db.refresh(items[0])
    db.refresh(items[1])
    assert (items[0].status, items[1].status) == ("queued", "draft")


def test_send_creates_spontaneous_application(db: Session, profile: Profile) -> None:
    [item] = enqueue(db, profile, [c.id for c in _companies(db, profile, 1)], "C", now=NOW)
    sender = _Sender()
    assert send_due(db, NOW + timedelta(hours=1), send=sender) == 1
    db.refresh(item)
    assert item.status == "sent" and sender.sent
    app = db.exec(select(Application).where(Application.outreach_id == item.id)).one()
    assert app.kind == "spontaneous" and app.status == "inviata" and app.sent_by == "da_solo"  # C: parte da sola


def test_an_approved_draft_is_sent_by_the_boss(db: Session, profile: Profile) -> None:
    """Modalità B: «Invia selezionate» è il clic del capo, «Andamento» la conta come sua (C0)."""
    [item] = enqueue(db, profile, [c.id for c in _companies(db, profile, 1)], "B", now=NOW)
    approve(db, profile, [item.id], now=NOW)
    assert send_due(db, NOW + timedelta(hours=1), send=_Sender()) == 1
    app = db.exec(select(Application).where(Application.outreach_id == item.id)).one()
    assert app.sent_by == "capo"


def test_blocked_or_recent_skipped_at_send_time(db: Session, profile: Profile) -> None:
    a, b = _companies(db, profile, 2)
    items = enqueue(db, profile, [a.id, b.id], "C", now=NOW)
    block(db, profile, a, "do_not_contact")  # bloccata dopo l'accodamento
    old = Outreach(company_id=b.id, profile_id=profile.id, status="sent", sent_at=NOW - timedelta(days=30))
    db.add(old)
    db.commit()
    sender = _Sender()
    assert send_due(db, NOW + timedelta(hours=1), send=sender) == 0
    for item in items:
        db.refresh(item)
    assert {i.status for i in items} == {"skipped"} and sender.sent == []


def test_smtp_error_pauses_until_tomorrow(db: Session, profile: Profile) -> None:
    items = enqueue(db, profile, [c.id for c in _companies(db, profile, 2)], "C", now=NOW)
    assert send_due(db, NOW + timedelta(hours=1), send=_Sender(fail=True)) == 0
    db.refresh(items[0])
    assert items[0].status == "requeued" and items[0].scheduled_time.date() > NOW.date()  # type: ignore[union-attr]
    ok = _Sender()
    assert send_due(db, NOW + timedelta(hours=2), send=ok) == 0 and ok.sent == []  # in pausa
    resume = NOW + timedelta(days=1, hours=1)
    assert send_due(db, resume, send=ok) == 1  # dopo la pausa uno alla volta, con nuovi intervalli
    for item in items:
        db.refresh(item)
    [waiting] = [i for i in items if i.status != "sent"]
    assert waiting.scheduled_time > resume  # type: ignore[operator]


def test_concurrent_send_due_respects_cap(db: Session, profile: Profile) -> None:
    # Tetto 1: qualunque ordine prendano i worker, parte un solo invio. Con tetto 2 il risultato dipendeva
    # dall'ordine: dopo un invio `_respace` sposta in avanti gli altri e il secondo worker trovava la coda vuota
    # (errore 292).
    update_settings(db, {"spont_daily_cap": 1})
    enqueue(db, profile, [c.id for c in _companies(db, profile, 5)], "C", now=NOW)
    sender = _Sender()
    results: list[int] = []

    def worker() -> None:
        with Session(engine) as s:
            results.append(send_due(s, NOW + timedelta(hours=2), send=sender))

    threads = [threading.Thread(target=worker) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [0, 0, 1] and len(sender.sent) == 1


def test_company_without_email_goes_to_manual_queue(db: Session, profile: Profile) -> None:
    [c] = _companies(db, profile, 1, email=False)
    [item] = enqueue(db, profile, [c.id], "C", now=NOW)
    assert item.status == "manual" and item.channel == "manual"
    manual_done(db, profile, item.id, "non_contattare", now=NOW)
    assert db.exec(select(CompanyBlock).where(CompanyBlock.company_id == c.id)).one()


def test_bounce_moves_to_manual_queue(db: Session, profile: Profile) -> None:
    [item] = enqueue(db, profile, [c.id for c in _companies(db, profile, 1)], "C", now=NOW)
    send_due(db, NOW + timedelta(hours=1), send=_Sender())
    db.refresh(item)
    bounce = AlertMessage(sender="Mail Delivery System <MAILER-DAEMON@posta.it>",
                          subject="Undelivered Mail Returned to Sender", html="",
                          text=f"Delivery to the following recipient failed permanently: {item.recipient}", date=None)
    assert handle_reply(db, profile, bounce) == "rimbalzo"
    db.refresh(item)
    assert item.status == "manual" and "rimbalzata" in (item.outcome or "")
    assert not db.exec(select(CompanyContact).where(CompanyContact.value == item.recipient)).all()


def test_reply_do_not_contact_blocks_forever(db: Session, profile: Profile) -> None:
    [c] = _companies(db, profile, 1)
    [item] = enqueue(db, profile, [c.id], "C", now=NOW)
    send_due(db, NOW + timedelta(hours=1), send=_Sender())
    db.refresh(item)
    reply = AlertMessage(sender=f"Ufficio HR <{item.recipient}>", subject="Re: Candidatura spontanea",
                         html="", text="Buongiorno, la preghiamo di non contattarci più. Saluti", date=None)
    assert handle_reply(db, profile, reply) == "non_contattare"
    assert db.exec(select(CompanyBlock).where(CompanyBlock.company_id == c.id,
                                              CompanyBlock.reason == "do_not_contact")).one()


def test_spontaneous_followup_once_at_14_days(db: Session, profile: Profile) -> None:
    from searchjob.applications.followup import due_followups

    [item] = enqueue(db, profile, [c.id for c in _companies(db, profile, 1)], "C", now=NOW)
    send_due(db, NOW + timedelta(hours=1), send=_Sender())
    app = db.exec(select(Application).where(Application.outreach_id == item.id)).one()
    assert app not in due_followups(db, NOW + timedelta(days=13))
    assert app.id in {a.id for a in due_followups(db, NOW + timedelta(days=15))}
    _ = SimpleNamespace


def test_prepare_without_ai_is_a_clear_error(client, superuser_token_headers: dict[str, str], db: Session,  # noqa: ANN001
                                             profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    """«Prepara selezionate» senza AI: errore chiaro, non un falso successo (prova guidata, 10/11/2026)."""
    from searchjob.ai.runner import AllModelsFailed
    from searchjob.core.config import settings

    def no_ai(session, profile, company):  # noqa: ANN001, ANN202
        raise AllModelsFailed(["Nessun provider AI collegato: aggiungine uno in Impostazioni"])

    monkeypatch.setattr(out_mod, "prepare_letter", no_ai)
    profile.owner_id = db.exec(select(User).where(User.email == settings.FIRST_SUPERUSER)).one().id
    db.add(profile)
    db.commit()
    [c] = _companies(db, profile, 1)
    r = client.post(f"{settings.API_V1_STR}/profiles/{profile.id}/outreach",
                    json={"company_ids": [str(c.id)], "mode": "B"}, headers=superuser_token_headers)
    assert r.status_code == 502
    assert "AI non disponibile" in r.json()["detail"]
    assert db.exec(select(Outreach).where(Outreach.company_id == c.id)).first() is None


@pytest.mark.parametrize("local", ["lavora-con-noi", "lavoraconnoi", "lavora_con_noi", "lavora.con.noi",
                                   "Lavora-Con-Noi", "lavoro"])
def test_work_with_us_box_is_a_jobs_box(local: str) -> None:
    assert out_mod._rank(f"{local}@acme.it", "acme.it") == 0


@pytest.mark.parametrize("local", ["mario.rossi", "lavorazioni", "lavorazioni-meccaniche",
                                   "lavora-con-noi-pec"])
def test_other_boxes_are_not_jobs_boxes(local: str) -> None:
    # una persona o un reparto produttivo non sono caselle per le candidature
    assert out_mod._rank(f"{local}@acme.it", "acme.it") is None


def test_stuck_sending_recovered_to_intervento(db: Session, profile: Profile) -> None:
    """B3: un invio rimasto «sending» dopo un crash passa a «intervento» (mai una seconda email da solo)."""
    old, fresh = _companies(db, profile, 2)
    stuck = Outreach(company_id=old.id, profile_id=profile.id, status="sending", recipient="hr@x.it",
                     claimed_at=NOW - timedelta(hours=1))
    busy = Outreach(company_id=fresh.id, profile_id=profile.id, status="sending", recipient="hr@y.it",
                    claimed_at=NOW - timedelta(minutes=2))
    db.add_all([stuck, busy])
    db.commit()
    sender = _Sender()
    send_due(db, NOW, send=sender)
    db.refresh(stuck)
    db.refresh(busy)
    assert stuck.status == "intervento" and stuck.outcome and busy.status == "sending" and sender.sent == []


def test_letter_ai_runs_without_open_writes(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    """B15: la lettera (AI) di ogni azienda si prepara senza scritture SQLite aperte."""
    from tests.utils.locks import write_lock_free

    free: list[bool] = []

    def spy(session, prof, company):  # type: ignore[no-untyped-def]
        free.append(write_lock_free())
        return PreparedLetter(f"Lettera per {company.name}", uuid.uuid4(), True)

    monkeypatch.setattr(out_mod, "prepare_letter", spy)
    enqueue(db, profile, [c.id for c in _companies(db, profile, 3)], "C", now=NOW)
    assert free == [True, True, True]
