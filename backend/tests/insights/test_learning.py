"""Apprendimento ed esportazione (spec dell'invio §7). Solo dati finti."""

import csv
import io
import uuid
from collections.abc import Generator
from datetime import timedelta
from typing import Any

import pytest
from sqlmodel import Session, delete, select

from searchjob.applications import gate
from searchjob.applications.export import export_applications
from searchjob.applications.models import Application, ApplicationEvent
from searchjob.insights.experiments import advance, assign
from searchjob.insights.learning import tune_min_vote
from searchjob.insights.models import Experiment
from searchjob.jobs import min_score_for_vote
from searchjob.jobs.models import Job, JobMatch
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings, SettingChange
from searchjob.settings.service import get_settings, update_settings
from tests.insights import test_experiments as _exp

NOW = _exp.NOW
profile = _exp.profile


@pytest.fixture(autouse=True)
def _clean(db: Session) -> Generator[None]:
    def wipe() -> None:
        db.exec(delete(Application))  # type: ignore[call-overload]
        db.exec(delete(SettingChange))  # type: ignore[call-overload]
        db.commit()
        update_settings(db, {"auto_apply_min_vote": None, "auto_apply_daily_cap": None}, log=False)

    wipe()
    yield
    wipe()


def _sent(db: Session, profile: Profile, vote: int, *, positive: bool = False, days: int = 40) -> Application:
    app = _exp._app(db, profile, positive=positive)
    app.sent_at = NOW - timedelta(days=days)
    db.add_all([app, JobMatch(job_id=app.job_id, profile_id=profile.id, score=min_score_for_vote(vote))])
    db.commit()
    return app


def _many(db: Session, profile: Profile, vote: int, n: int, positive: int) -> None:
    for i in range(n):
        _sent(db, profile, vote, positive=i < positive)


def test_defaults_are_30_and_60() -> None:
    assert (AppSettings().exp_min_n, AppSettings().exp_cap) == (30, 60)


@pytest.mark.parametrize(("n", "verdict"), [(29, "insufficient"), (30, "winner:B")])
def test_no_conclusion_before_30_per_variant(db: Session, profile: Profile, n: int, verdict: str) -> None:
    from searchjob.insights.models import ApplicationVariant

    update_settings(db, {"exp_min_n": None, "exp_cap": None})
    for letter, positives in (("A", 2), ("B", 20)):
        for i in range(n):
            app = _exp._app(db, profile, positive=i < positives)
            db.add(ApplicationVariant(application_id=app.id, experiment="lettera", variant=letter))
    db.commit()
    assert advance(db, profile, now=NOW) == verdict


def test_29_outcomes_move_nothing_30_raise_the_vote(db: Session, profile: Profile) -> None:
    _many(db, profile, 8, 15, 0)
    _many(db, profile, 9, 14, 10)
    assert tune_min_vote(db, now=NOW) is None
    _sent(db, profile, 9, positive=True)
    assert tune_min_vote(db, now=NOW) == 9 and get_settings(db).auto_apply_min_vote == 9
    row = db.exec(select(SettingChange).where(SettingChange.key == "auto_apply_min_vote")).one()
    assert (row.before, row.after, row.who) == (8, 9, "SearchJob") and "15" in (row.reason or "")
    assert tune_min_vote(db, now=NOW) is None  # servono 30 esiti nuovi dopo l'ultimo spostamento


def test_good_floor_lowers_and_never_outside_7_9(db: Session, profile: Profile) -> None:
    _many(db, profile, 8, 15, 9)
    _many(db, profile, 9, 15, 6)
    assert tune_min_vote(db, now=NOW) == 7
    db.exec(delete(SettingChange))  # type: ignore[call-overload]
    update_settings(db, {"auto_apply_min_vote": 7}, log=False)
    assert tune_min_vote(db, now=NOW) is None  # a 7 non si scende


def test_open_outcomes_do_not_count(db: Session, profile: Profile) -> None:
    for i in range(40):
        _sent(db, profile, 8 + i % 2, days=5)
    assert tune_min_vote(db, now=NOW) is None


def test_daily_cap_stays_within_five(db: Session) -> None:
    update_settings(db, {"auto_apply_daily_cap": 20}, log=False)
    assert gate.limits_for(db).daily_cap == 5


def test_form_experiments_skip_the_email_subject(db: Session, profile: Profile) -> None:
    from searchjob.insights.experiments import FORM_EXPERIMENTS

    db.add(Experiment(key="lettera", status="done"))
    db.commit()
    assert assign(db, _exp._app(db, profile), only=FORM_EXPERIMENTS) is None  # attivo: «oggetto»


def test_export_csv_and_xlsx(db: Session, profile: Profile) -> None:
    job = Job(profile_id=profile.id, data={"title": "=CMD()", "company": "Acme Finta"}, source="manual")
    db.add(job)
    db.commit()
    app = Application(id=uuid.uuid4(), profile_id=profile.id, job_id=job.id, status="inviata", sent_at=NOW,
                      channel="form", outcome="incerto", note="nota")
    db.add(app)
    db.commit()
    db.add(ApplicationEvent(application_id=app.id, kind="risposta_colloquio"))
    db.commit()
    rows = list(csv.reader(io.StringIO(export_applications(db, profile, "csv").decode("utf-8-sig")), delimiter=";"))
    line: dict[str, Any] = dict(zip(rows[0], rows[1], strict=True))
    assert line["Titolo"] == "'=CMD()" and line["Azienda"] == "Acme Finta" and line["Canale"] == "modulo"
    assert line["Esito dell'invio"] == "incerto" and line["Risposta"] == "colloquio" and line["Voto"] == ""
    assert export_applications(db, profile, "xlsx")[:2] == b"PK"


def test_export_empty_profile(db: Session, profile: Profile) -> None:
    assert export_applications(db, profile, "csv").decode("utf-8-sig").count("\n") == 1


def test_tuning_runs_once_a_day_and_its_error_stays_there(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.applications import auto_apply

    calls: list[int] = []

    def broken(session: Session) -> None:
        calls.append(1)
        raise RuntimeError("guasto finto")

    monkeypatch.setattr(auto_apply, "tune_min_vote", broken)
    monkeypatch.setattr(auto_apply, "_last_tune", float("-inf"))
    auto_apply._tune_daily(db)
    auto_apply._tune_daily(db)
    assert calls == [1]


@pytest.mark.parametrize(("low", "high"), [(7, 8), (9, 7)])
def test_the_vote_never_leaves_the_limits_chosen_by_the_user(db: Session, profile: Profile, low: int,
                                                             high: int) -> None:
    update_settings(db, {"auto_learn_min_vote": low, "auto_learn_max_vote": high}, log=False)
    _many(db, profile, 8, 15, 0)
    _many(db, profile, 9, 15, 11)  # salirebbe a 9
    assert tune_min_vote(db, now=NOW) is None  # oltre il massimo scelto, o limiti al contrario: fermo
    update_settings(db, {"auto_learn_min_vote": None, "auto_learn_max_vote": None}, log=False)
