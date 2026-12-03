"""Correzioni della revisione finale della Fase 5 (risultati ed esperimenti)."""

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from sqlmodel import Session, delete, select

from searchjob.applications.models import Application
from searchjob.insights.experiments import assign, send_window
from searchjob.insights.metrics import GROUPS
from searchjob.insights.models import ApplicationVariant, Experiment, InsightProposal
from searchjob.insights.proposals import apply, revert
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from searchjob.settings.models import AppSettings
from searchjob.settings.service import get_settings, update_settings


@pytest.fixture
def profile(db: Session) -> Profile:
    for model in (InsightProposal, Experiment, AppSettings):
        db.exec(delete(model))  # type: ignore[call-overload]
    db.commit()
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Fr {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    return p


def test_send_window_in_italian_time() -> None:
    winter = datetime(2026, 11, 9, 8, 30, tzinfo=UTC)  # 9:30 in Italia
    assert send_window("mattina", winter) == winter
    assert send_window("mattina", winter.replace(hour=11)) == datetime(2026, 11, 10, 8, tzinfo=UTC)
    summer = datetime(2026, 7, 1, 11, tzinfo=UTC)  # 13:00 in Italia (ora legale)
    assert send_window("pomeriggio", summer) == datetime(2026, 7, 1, 12, tzinfo=UTC)


def test_hour_and_day_groups_in_italian_time() -> None:
    app = SimpleNamespace(sent_at=datetime(2026, 11, 8, 23, 30, tzinfo=UTC))  # lunedì 00:30 in Italia
    assert GROUPS["giorno"](None, None, app, None) == "lunedì"
    app = SimpleNamespace(sent_at=datetime(2026, 11, 9, 11, 30, tzinfo=UTC))  # 12:30 in Italia
    assert GROUPS["fascia_oraria"](None, None, app, None) == "pomeriggio"


def test_send_window_experiment_not_assigned_to_normal_applications(db: Session, profile: Profile) -> None:
    for key in ("lettera", "oggetto", "cv_sommario"):
        db.add(Experiment(key=key, status="done", result="no_difference"))
    db.commit()
    job = Job(profile_id=profile.id, data={"title": "Magazziniere"})
    db.add(job)
    db.commit()
    app = Application(profile_id=profile.id, job_id=job.id)
    db.add(app)
    db.commit()
    assert assign(db, app) is None
    assert db.get(ApplicationVariant, app.id) is None
    db.exec(delete(Experiment))  # type: ignore[call-overload]
    db.commit()


def _variant(db: Session, profile: Profile, key: str, param: str) -> InsightProposal:
    prop = InsightProposal(profile_id=profile.id, kind="variante", target=key,
                           new_value={"esperimento": key, "param": param})
    db.add(prop)
    db.commit()
    return prop


def test_revert_restores_only_its_own_variant(db: Session, profile: Profile) -> None:
    lettera, oggetto = _variant(db, profile, "lettera", "lunga"), _variant(db, profile, "oggetto", "ruolo")
    apply(db, lettera)
    apply(db, oggetto)
    revert(db, lettera)
    assert get_settings(db).default_variants == {"oggetto": "ruolo"}
    revert(db, oggetto)
    assert get_settings(db).default_variants == {}


def test_apply_twice_keeps_previous_value(db: Session, profile: Profile) -> None:
    update_settings(db, {"score_threshold": 70})
    prop = InsightProposal(profile_id=profile.id, kind="soglia", target="score_threshold",
                           new_value={"score_threshold": 80})
    db.add(prop)
    db.commit()
    assert apply(db, prop) is True
    assert apply(db, prop) is False  # doppio clic: non sovrascrive il valore da ripristinare
    revert(db, prop)
    assert get_settings(db).score_threshold == 70


def test_global_proposals_need_admin(client, normal_user_token_headers: dict[str, str], db: Session) -> None:  # noqa: ANN001
    from searchjob.core.config import settings

    db.exec(delete(AppSettings))  # type: ignore[call-overload]
    user = db.exec(select(User).where(User.email == settings.EMAIL_TEST_USER)).one()
    p = Profile(owner_id=user.id, name=f"Nonadmin {uuid.uuid4().hex[:12]}")
    db.add(p)
    db.commit()
    prop = InsightProposal(profile_id=p.id, kind="soglia", target="score_threshold", new_value={"score_threshold": 95})
    db.add(prop)
    db.commit()
    r = client.post(f"{settings.API_V1_STR}/insights/proposals/{prop.id}/apply", headers=normal_user_token_headers)
    assert r.status_code == 403
    assert get_settings(db).score_threshold != 95
