import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications import mailer as mailer_mod
from searchjob.applications.models import Application, ApplicationEvent, MailAccount
from searchjob.applications.summary import send_weekly_summaries, weekly_summary
from searchjob.core.config import settings
from searchjob.core.vault import vault
from searchjob.jobs import search
from searchjob.jobs.models import Job, JobMatch, Source
from searchjob.jobs.sources import register_adapter
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.notifications.service import notify
from searchjob.profiles.models import Profile
from searchjob.settings.service import update_settings
from tests.fakes.fake_mailer import FakeMailer
from tests.jobs.test_search import _FakeAdapter, _Scorer

API = settings.API_V1_STR


@pytest.fixture()
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Notifiche {uuid.uuid4().hex[:12]}")  # type: ignore[union-attr]
    db.add_all([p, ProviderConnection(kind="api", provider="anthropic", label="cloud")])
    db.commit()
    return p


def _notes(db: Session, profile: Profile, kind: str) -> list[Notification]:
    return list(db.exec(select(Notification).where(Notification.profile_id == profile.id, Notification.kind == kind)))


def test_notify_deduplicated_within_a_day(db: Session, profile: Profile) -> None:
    first = notify(db, profile.id, "risposta", "Risposta da Acme", link="/candidature/1")
    again = notify(db, profile.id, "risposta", "Risposta da Acme", link="/candidature/1")
    assert first.id == again.id and len(_notes(db, profile, "risposta")) == 1


def test_above_threshold_notified_once(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "provider_factory", lambda conn: _Scorer())
    monkeypatch.setattr(search, "link_dead", lambda url, client=None: False)
    register_adapter(_FakeAdapter("t_notifica", [{"title": "Magazziniere", "company": "Alfa"},
                                                 {"title": "Contabile", "company": "Beta"}]))
    db.add(Source(profile_id=profile.id, kind="t_notifica"))
    db.commit()
    search.run_search(db, profile)
    search.run_search(db, profile)
    notes = _notes(db, profile, "sopra_soglia")
    assert len(notes) == 1 and "Magazziniere" in notes[0].title and notes[0].link.startswith("/annunci")
    update_settings(db, {"notify_above_threshold": False})
    register_adapter(_FakeAdapter("t_notifica2", [{"title": "Magazziniere notte", "company": "Gamma"}]))
    db.add(Source(profile_id=profile.id, kind="t_notifica2"))
    db.commit()
    search.run_search(db, profile)
    assert len(_notes(db, profile, "sopra_soglia")) == 1
    update_settings(db, {"notify_above_threshold": None})


def _sent_app(db: Session, profile: Profile, days: int = 2, **kw: Any) -> Application:
    job = Job(profile_id=profile.id, data={"title": "Operaio", "company": "Acme"})
    db.add(job)
    db.commit()
    app = Application(profile_id=profile.id, job_id=job.id, sent_at=datetime.now(UTC) - timedelta(days=days), **kw)
    db.add(app)
    db.commit()
    return app


def test_summary_counts(db: Session, profile: Profile) -> None:
    job = Job(profile_id=profile.id, data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    db.add(JobMatch(job_id=job.id, profile_id=profile.id, score=88))
    a = _sent_app(db, profile, status="colloquio", interview_at=datetime.now(UTC) + timedelta(days=3))
    _sent_app(db, profile, status="pronta")
    preview = _sent_app(db, profile, status="anteprima")  # C0c: da inviare, mai contata come inviata
    preview.sent_at = None
    db.add(preview)
    _sent_app(db, profile, days=40, status="inviata")  # fuori dalla settimana
    db.add(ApplicationEvent(application_id=a.id, kind="risposta_colloquio", detail="x"))
    db.commit()
    s = weekly_summary(db, profile, datetime.now(UTC) - timedelta(days=7))
    assert (s["annunci_trovati"], s["sopra_soglia"], s["candidature_inviate"], s["risposte"], s["colloqui"]) == \
        (5, 1, 2, 1, 1)  # 5 annunci creati in settimana (anche quelli delle candidature)
    assert any("conferma" in p.lower() for p in s["prossimi_passi"])
    assert any(p.startswith("1 candidatura da inviare") for p in s["prossimi_passi"])


def test_summary_email_only_when_enabled(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    vault.reset()
    vault.setup("password-test")
    address = f"finto-{uuid.uuid4().hex[:12]}@example.com"
    vault.put_secret(f"smtp:{address}", "segreta")
    db.add(MailAccount(address=address, owner_id=profile.owner_id, smtp_host="smtp.example.com"))
    db.commit()
    mail = FakeMailer()
    monkeypatch.setattr(mailer_mod, "mailer", mail)
    # qui si prova l'email, non il commento dell'Assistente (tests/insights): acceso, per ognuno dei ~1200 profili
    # lasciati dagli altri test provava tutta la catena dei modelli, 155 s su 387 della suite (S3, misura cProfile)
    update_settings(db, {"ai_weekly_comment": False})
    try:
        send_weekly_summaries(db)
        assert mail.sent == [] and _notes(db, profile, "riepilogo")
        update_settings(db, {"weekly_summary_email": True})
        db.exec(__import__("sqlmodel").delete(Notification))  # type: ignore[call-overload]
        db.commit()
        send_weekly_summaries(db)
        mine = [m for m in mail.sent if profile.name in m["subject"]]  # nel DB dei test ci sono altri profili
        assert len(mine) == 1 and "riepilogo" in mine[0]["subject"].lower()
        send_weekly_summaries(db)  # già inviato questa settimana
        assert len([m for m in mail.sent if profile.name in m["subject"]]) == 1
    finally:
        update_settings(db, {"weekly_summary_email": None, "ai_weekly_comment": True})


def test_empty_profile_summary_no_crash(db: Session, profile: Profile) -> None:
    s = weekly_summary(db, profile, datetime.now(UTC) - timedelta(days=7))
    assert s["annunci_trovati"] == 0 and s["prossimi_passi"] == []


def test_notifications_api_and_ownership(client: Any, superuser_token_headers: dict[str, str],
                                         normal_user_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Campanella {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    note = notify(db, uuid.UUID(pid), "colloquio", "Colloquio con Acme", link="/candidature/x")
    url = f"{API}/profiles/{pid}/notifications"
    assert client.get(url, headers=normal_user_token_headers).status_code == 404
    assert client.post(f"{API}/notifications/{note.id}/read", headers=normal_user_token_headers).status_code == 404
    assert [n["title"] for n in client.get(f"{url}?unread=true", headers=h).json()] == ["Colloquio con Acme"]
    assert client.post(f"{API}/notifications/{note.id}/read", headers=h).status_code == 200
    assert client.get(f"{url}?unread=true", headers=h).json() == []
    notify(db, uuid.UUID(pid), "risposta", "Altra", link="/y")
    assert client.post(f"{API}/profiles/{pid}/notifications/read-all", headers=h).json() == {"letti": 1}


def test_summary_interview_time_in_italian_time(db: Session, profile: Profile) -> None:
    when = datetime(datetime.now(UTC).year + 1, 1, 20, 9, 30, tzinfo=UTC)  # inverno: Roma = UTC+1
    _sent_app(db, profile, status="colloquio", interview_at=when)
    s = weekly_summary(db, profile, datetime.now(UTC) - timedelta(days=7))
    assert any("alle 10:30" in p for p in s["prossimi_passi"]), s["prossimi_passi"]


def test_dedup_keeps_different_messages(db: Session, profile: Profile) -> None:
    a = notify(db, profile.id, "risposta", "Risposta da abbinare: Colloquio Acme", link="/candidature")
    b = notify(db, profile.id, "risposta", "Risposta da abbinare: Esito Beta", link="/candidature")
    assert a.id != b.id and len(_notes(db, profile, "risposta")) == 2


def test_weekly_summary_error_on_one_profile_does_not_stop_others(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.applications import summary

    owner = db.exec(select(User)).first()
    assert owner is not None
    made = []
    for _ in range(2):
        p = Profile(owner_id=owner.id, name=f"Ciclo {uuid.uuid4().hex[:12]}", sheet={})
        db.add(p)
        db.commit()
        made.append(p.id)
    db.exec(delete(Notification).where(Notification.kind == "riepilogo"))
    db.commit()
    real = summary.weekly_summary

    def flaky(session: Session, profile: Profile, since: datetime) -> dict[str, Any]:
        if profile.id == made[0]:
            raise RuntimeError("profilo rotto")
        return real(session, profile, since)

    monkeypatch.setattr(summary, "weekly_summary", flaky)
    summary.send_weekly_summaries(db)
    got = {n.profile_id for n in db.exec(select(Notification).where(Notification.kind == "riepilogo"))}
    assert made[1] in got and made[0] not in got


def test_weekly_comment_error_keeps_summary_and_is_not_retried(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.applications import summary

    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Commento {uuid.uuid4().hex[:12]}", sheet={})
    db.add(p)
    db.commit()
    calls: list[object] = []

    def boom(session: Session, profile: Profile) -> list[str]:
        calls.append(profile.id)
        raise RuntimeError("commento rotto")

    monkeypatch.setattr(summary, "weekly_comment", boom)
    summary.send_weekly_summaries(db)
    summary.send_weekly_summaries(db)
    mine = db.exec(select(Notification).where(Notification.profile_id == p.id, Notification.kind == "riepilogo")).all()
    assert len(mine) == 1 and "Osservazioni" not in mine[0].body
    assert calls.count(p.id) == 1
