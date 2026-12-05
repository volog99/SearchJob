import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlmodel import Session, select

from searchjob.applications.models import MailAccount
from searchjob.core import clock
from searchjob.core.vault import vault
from searchjob.jobs.models import Source
from searchjob.jobs.sources import SearchQuery, fetch_source
from searchjob.jobs.sources.email_alert import parse_alert
from searchjob.mail import imap
from searchjob.models import User
from searchjob.profiles.models import Profile

FIX = Path(__file__).parents[1] / "fixtures" / "email"


def _parse(name: str) -> list[Any]:
    return parse_alert(imap.alert_from_bytes((FIX / name).read_bytes()))


def test_linkedin_alert_extracts_jobs_with_external_id() -> None:
    jobs = _parse("linkedin.eml")
    assert [j.external_id for j in jobs] == ["linkedin:4012345678", "linkedin:4098765432"]
    first = jobs[0]
    assert first.title == "Magazziniere carrellista" and first.company == "Logistica Finta Srl"
    assert first.location == "Bergamo, Lombardia, Italia"
    assert first.url == "https://www.linkedin.com/jobs/view/4012345678/"
    assert first.posted_at and first.posted_at.startswith("2026-11-02")
    assert "html" not in first.raw and "text" not in first.raw


def test_indeed_and_infojobs_alerts() -> None:
    indeed = _parse("indeed.eml")
    assert [(j.title, j.company, j.location) for j in indeed] == [
        ("Operaio generico", "Officina Finta Snc", "Brescia, Lombardia"),
        ("Saldatore a filo", "Metalli Esempio Srl", "Bergamo")]
    assert indeed[0].external_id == "indeed:a1b2c3d4e5f60718"
    infojobs = _parse("infojobs.eml")
    assert len(infojobs) == 1 and infojobs[0].title == "Mulettista"
    assert infojobs[0].external_id == "infojobs:7a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d"
    assert infojobs[0].url == "https://www.infojobs.it/bergamo/mulettista/of-i7a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d"


def test_unknown_sender_fallback_subject_and_link() -> None:
    jobs = _parse("sconosciuto.eml")
    assert len(jobs) == 1
    assert jobs[0].title == "Offerta: autista patente C a Treviglio"
    assert jobs[0].url == "https://agenzia-ignota.example/offerte/123"
    assert jobs[0].raw["ripiego"] is True


def test_broken_charset_no_exception() -> None:
    jobs = _parse("charset_rotto.eml")
    assert isinstance(jobs, list)
    empty = parse_alert(imap.AlertMessage(sender="", subject="", html="", text="", date=None))
    assert empty == []


class _FakeFolder:
    def __init__(self, log: dict[str, Any]) -> None:
        self.log = log

    def set(self, folder: str, readonly: bool = False) -> None:
        self.log["folder"], self.log["readonly"] = folder, readonly


class _FakeBox:
    log: dict[str, Any] = {}
    fail = False

    def __init__(self, host: str, port: int, timeout: float | None = None) -> None:
        self.log.update(host=host, port=port, timeout=timeout)
        self.folder = _FakeFolder(self.log)

    def login(self, user: str, password: str, initial_folder: str | None = "INBOX") -> _FakeBox:
        if self.fail:
            raise OSError(f"login failed for {user} with {password}")
        self.log["initial_folder"] = initial_folder
        return self

    def __enter__(self) -> _FakeBox:
        return self

    def __exit__(self, *a: object) -> None:
        return None

    def fetch(self, criteria: Any, **kw: Any) -> list[Any]:
        self.log.update(kw)
        from imap_tools import MailMessage
        return [MailMessage.from_bytes((FIX / "linkedin.eml").read_bytes())]


def _setup(db: Session, monkeypatch: Any, fail: bool) -> Source:
    monkeypatch.setattr(imap, "MailBox", _FakeBox)
    _FakeBox.log, _FakeBox.fail = {}, fail
    vault.reset()
    vault.setup("password-test")
    owner = db.exec(select(User)).first()
    assert owner is not None
    address = f"finto-{uuid.uuid4().hex[:12]}@example.com"
    vault.put_secret(f"smtp:{address}", "segreta-123")
    profile = Profile(owner_id=owner.id, name="Imap")
    db.add_all([profile, MailAccount(address=address, owner_id=owner.id, smtp_host="smtp.example.com")])
    db.commit()
    source = Source(profile_id=profile.id, kind="email_alert", config={"address": address})
    db.add(source)
    db.commit()
    return source


def test_fetch_never_marks_seen(db: Session, monkeypatch: Any) -> None:
    source = _setup(db, monkeypatch, fail=False)
    jobs = fetch_source(db, source, SearchQuery(), httpx.Client())
    log = _FakeBox.log
    assert len(jobs) == 2
    assert log["mark_seen"] is False and log["readonly"] is True and log["folder"] == "Annunci"
    assert log["host"] == "imap.example.com" and log["port"] == 993 and log["initial_folder"] is None
    assert source.status == "attiva" and source.last_run_at is not None
    assert source.last_run_at.date() == datetime.now(UTC).date()  # last_run_at è in UTC


def test_first_fetch_window_counts_from_rome_day(db: Session, monkeypatch: Any) -> None:
    """SB3: la prima lettura parte da «oggi» a Roma meno la finestra, non dal giorno del PC."""
    from searchjob.jobs.sources.email_alert import WINDOW_DAYS

    source = _setup(db, monkeypatch, fail=False)
    seen: list[date] = []
    monkeypatch.setattr(clock, "today_rome", lambda now=None: date(2026, 1, 16))
    monkeypatch.setattr(imap, "fetch_alert_messages", lambda account, password, folder, since: seen.append(since) or [])
    fetch_source(db, source, SearchQuery(), httpx.Client())
    assert seen == [date(2026, 1, 16) - timedelta(days=WINDOW_DAYS)]


@pytest.mark.parametrize(("last_run", "since"), [(datetime(2026, 1, 15, 10, tzinfo=UTC), date(2026, 1, 14)),
                                                 (datetime(2026, 1, 15, 23, 30, tzinfo=UTC), date(2026, 1, 15))])
def test_next_fetch_starts_the_rome_day_before_the_last_run(db: Session, monkeypatch: Any, last_run: datetime,
                                                            since: date) -> None:
    """Giorno a Roma dell'ultima lettura, con un giorno di margine come in mail/replies.py: il server IMAP confronta
    solo la data, nel suo fuso, e un margine stretto perderebbe gli avvisi arrivati intorno a mezzanotte."""
    source = _setup(db, monkeypatch, fail=False)
    source.last_run_at = last_run
    db.add(source)
    db.commit()
    seen: list[date] = []
    monkeypatch.setattr(imap, "fetch_alert_messages", lambda account, password, folder, since: seen.append(since) or [])
    fetch_source(db, source, SearchQuery(), httpx.Client())
    assert seen == [since]


def test_wrong_credentials_sets_source_error(db: Session, monkeypatch: Any) -> None:
    source = _setup(db, monkeypatch, fail=True)
    assert fetch_source(db, source, SearchQuery(), httpx.Client()) == []
    assert source.status == "errore" and source.last_run_at is None
    assert source.last_error and "segreta-123" not in source.last_error and "IMAP" in source.last_error


def test_other_users_mail_account_not_used(db: Session, monkeypatch: Any) -> None:
    from searchjob.crud import create_user
    from searchjob.models import UserCreate

    source = _setup(db, monkeypatch, fail=False)
    stranger = create_user(session=db, user_create=UserCreate(email="estraneo@example.com", password="password-123"))
    db.add(MailAccount(address="altrui@example.com", owner_id=stranger.id, smtp_host="smtp.example.com"))
    db.commit()
    source.config = {"address": "altrui@example.com"}
    assert fetch_source(db, source, SearchQuery(), httpx.Client()) == []
    assert source.status == "da_configurare" and "host" not in _FakeBox.log  # nessun account proprio


@pytest.mark.parametrize(("host", "expected"), [
    ("imap.gmail.com", ["Gmail", "password per le app", "IMAP attivo"]),
    ("outlook.office365.com", ["Outlook", "password"]),
    ("imap.example.com", ["imap.example.com", "password"]),
])
def test_login_refused_message_is_specific(host: str, expected: list[str]) -> None:
    message = imap.login_error_message(host)
    assert all(part in message for part in expected)


def test_login_refused_by_server_gives_clear_message(db: Session, monkeypatch: Any) -> None:
    from imap_tools.errors import MailboxLoginError

    source = _setup(db, monkeypatch, fail=False)
    account = db.exec(select(MailAccount).where(MailAccount.address == source.config["address"])).one()
    account.smtp_host = "smtp.gmail.com"
    db.add(account)
    db.commit()

    def refuse(_self: _FakeBox, user: str, password: str, initial_folder: str | None = "INBOX") -> _FakeBox:
        raise MailboxLoginError(("NO", [f"[AUTHENTICATIONFAILED] {user} {password} {initial_folder}".encode()]), "OK")

    monkeypatch.setattr(_FakeBox, "login", refuse)
    assert fetch_source(db, source, SearchQuery(), httpx.Client()) == []
    error = source.last_error or ""
    assert source.status == "errore" and "password per le app" in error and "Gmail" in error
    assert "segreta-123" not in error and source.config["address"] not in error
