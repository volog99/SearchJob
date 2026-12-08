import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session, delete, select

from searchjob.ai import runner
from searchjob.ai.models import ProviderConnection
from searchjob.applications.models import Application
from searchjob.insights import advice, weekly
from searchjob.insights.weekly import weekly_comment
from searchjob.jobs.models import Job
from searchjob.models import User
from searchjob.profiles.models import Profile
from tests.fakes.fake_provider import FakeProvider
from tests.insights.test_andamento import _restricted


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
    fake = FakeProvider([json.dumps({"risposta": "- Canale: dati pochi (0 su 15).\n- Fonte: dati pochi (0 su 15)."})])
    monkeypatch.setattr(runner, "provider_factory", lambda conn: fake)
    lines = weekly_comment(db, profile)
    assert lines == ["Canale: dati pochi (0 su 15).", "Fonte: dati pochi (0 su 15)."]
    sent = json.dumps(fake.calls)
    assert "Ditta Segreta" not in sent and "Magazziniere" not in sent and "Mario" not in sent
    payload = json.loads(fake.calls[0]["messages"][-1]["content"])
    assert payload["compito"] == "andamento" and payload["groups"]["fonte"][0]["n"] == 3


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


def test_page_only_advice_stays_out_of_the_digest(db: Session, profile: Profile,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    full = _restricted()  # pochi gruppi: senza il filtro stipendio e competenze entrerebbero nei primi tre
    assert {c.key for c in advice.advise(db, profile, full)} >= {"stipendio", "competenze", "concorsi"}
    seen: list[str] = []

    def write(session: Session, p: Profile, data: object, found: list[advice.Consiglio]) -> tuple[list[str], bool]:
        seen.extend(c.key for c in found)
        return ["ok"], True

    monkeypatch.setattr(weekly, "digest_report", lambda *args: full)
    monkeypatch.setattr(advice, "write", write)
    assert weekly.weekly_comment(db, profile) == ["ok"]
    # un esperimento lasciato da un altro test può aggiungere «variante»: qui conta solo che le voci da pagina restino fuori
    assert "fonte" in seen and not {"stipendio", "competenze", "concorsi"} & set(seen)


def test_weekly_comment_skips_page_only_readings(db: Session, profile: Profile, monkeypatch: pytest.MonkeyPatch) -> None:
    from searchjob.insights import report as report_mod

    def boom(*args: object, **kwargs: object) -> None:
        raise AssertionError("letture da pagina nel commento settimanale")

    for name in ("_skills", "_pay", "_concorsi"):
        monkeypatch.setattr(report_mod, name, boom)
    seen: list[object] = []
    monkeypatch.setattr(advice, "write", lambda s, p, data, found: (seen.append(data) or ["ok"], True))
    assert weekly.weekly_comment(db, profile) == ["ok"]
    data = seen[0]
    assert not data.skills.items and not data.pay.items and not data.concorsi.items  # type: ignore[attr-defined]
