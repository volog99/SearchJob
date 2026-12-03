import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.models import Application
from searchjob.insights.weekly import weekly_comment
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider


@pytest.fixture
def profile(db: Session) -> Profile:
    owner = db.exec(select(User)).first()
    assert owner is not None
    p = Profile(owner_id=owner.id, name=f"Wk {uuid.uuid4().hex[:12]}", sheet={"basics": {"name": "Mario Finto"}})
    db.add(p)
    db.commit()
    for i in range(3):
        job = Job(profile_id=p.id, source="adzuna", data={"title": "Magazziniere", "company": "Ditta Segreta S.r.l."})
        db.add(job)
        db.commit()
        db.add(Application(profile_id=p.id, job_id=job.id, status="inviata",
                           sent_at=datetime.now(UTC) - timedelta(days=40 + i)))
    db.commit()
    return p


def test_payload_only_aggregates(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))
    db.commit()
    fake = FakeProvider([json.dumps({"risposta": "- Le candidature via email non ricevono risposte.\n"
                                                 "- Prova a candidarti entro 7 giorni dalla pubblicazione."})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    lines = weekly_comment(db, profile)
    assert lines == ["Le candidature via email non ricevono risposte.",
                     "Prova a candidarti entro 7 giorni dalla pubblicazione."]
    sent = json.dumps(fake.calls)
    assert "Ditta Segreta" not in sent and "Magazziniere" not in sent and "Mario" not in sent
    payload = json.loads(fake.calls[0]["messages"][-1]["content"])
    assert payload["compito"] == "risultati" and payload["gruppi"]["fonte"][0]["n"] == 3


def test_no_provider_no_comment(db: Session, profile: Profile) -> None:
    db.exec(delete(ProviderConnection))  # type: ignore[call-overload]
    db.commit()
    assert weekly_comment(db, profile) is None


def test_comment_off_in_settings(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.settings.service import update_settings

    db.add(ProviderConnection(kind="api", provider="anthropic", label="cloud"))  # il provider c'è
    db.commit()
    monkeypatch.setattr(runner, "provider_factory", lambda conn: pytest.fail("nessuna chiamata"))
    update_settings(db, {"ai_weekly_comment": False})
    try:
        assert weekly_comment(db, profile) is None
    finally:
        update_settings(db, {"ai_weekly_comment": True})
