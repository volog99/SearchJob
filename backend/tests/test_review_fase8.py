"""Correzioni della revisione finale della Fase 8 (un test per problema)."""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from searchjob.commute import routing
from searchjob.commute.models import RouteCache
from searchjob.commute.service import is_remote
from searchjob.core.config import settings
from searchjob.courses import search as courses
from searchjob.jobs.models import JobPosting
from searchjob.jobs.websearch import WebResult
from searchjob.models import User
from searchjob.notifications.models import Notification
from searchjob.obligations import service as obligations
from searchjob.obligations.rules import Support, schedule
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def _profile(db: Session, **kw: object) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Rev8 {uuid.uuid4().hex[:12]}", **kw)  # type: ignore[union-attr,arg-type]
    db.add(p)
    db.commit()
    return p


def test_preferences_save_keeps_supports(client: TestClient, superuser_token_headers: dict[str, str]) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Rev8 pref {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    client.put(f"{API}/profiles/{pid}/supports", json=[{"kind": "naspi", "domanda": "2026-11-01"}], headers=h)
    client.put(f"{API}/profiles/{pid}/preferences", json={}, headers=h)  # «Azzera tutto» o salvataggio vecchio
    assert client.get(f"{API}/profiles/{pid}/supports", headers=h).json()[0]["kind"] == "naspi"


def test_two_reminders_same_day_are_both_notified(db: Session) -> None:
    p = _profile(db, preferences={"sostegni": [{"kind": "naspi", "domanda": "2026-11-01"}]})
    obligations.add_summons(db, p.id, datetime(2026, 11, 16, 8, tzinfo=UTC), "CPI", None)
    sent = obligations.send_reminders(db, p, datetime(2026, 11, 15, 9, tzinfo=UTC))
    notes = db.exec(select(Notification).where(Notification.profile_id == p.id, Notification.kind == "obbligo")).all()
    assert sent >= 2 and len(notes) == sent


def test_negotiation_never_asks_less_than_offered(db: Session) -> None:
    from searchjob.applications.models import Application
    from searchjob.jobs.models import Job
    from searchjob.offers.negotiate import build_payload

    p = _profile(db, preferences={"salary_min": 30000, "salary_unit": "ral"})
    job = Job(profile_id=p.id, source="manuale", data={"title": "Capo turno", "salary_min": 35000, "salary_unit": "ral"})
    db.add(job)
    db.commit()
    app = Application(profile_id=p.id, job_id=job.id, status="offerta")
    db.add(app)
    db.commit()
    assert build_payload(db, p, app, cite_others=False)["ral_desiderata"] is None


def test_fallback_distance_uses_the_resolved_homonym(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    db.exec(__import__("sqlmodel").delete(RouteCache))  # type: ignore[call-overload]
    db.commit()
    r = routing.route(db, "Castro (LE)", "Bergamo", "auto")  # routing spento nei test: stima
    assert r is not None and r.estimate and r.km > 700  # Castro (LE), non Castro (BG) a 40 km


def test_hybrid_ad_is_not_remote() -> None:
    hybrid = JobPosting(title="Impiegato", description="Possibilità di lavoro da remoto 2 giorni a settimana")
    assert not is_remote(hybrid)
    assert is_remote(JobPosting(title="Assistenza clienti full remote"))


def test_failed_course_search_is_not_cached(db: Session) -> None:
    p = _profile(db, sheet={"basics": {"location": {"city": "Bergamo"}}})

    class Backend:
        def __init__(self, results: list[WebResult]) -> None:
            self.results, self.calls = results, 0

        def search(self, query: str, max_results: int = 10) -> list[WebResult]:
            self.calls += 1
            return self.results

    empty = Backend([])
    now = datetime(2026, 11, 10, 9, tzinfo=UTC)
    assert courses.search(db, p, "Saldatura", backend=empty, now=now).fallback
    found = Backend([WebResult(url="https://www.regione.lombardia.it/x", title="Corso gratuito", snippet="GOL")])
    out = courses.search(db, p, "Saldatura", backend=found, now=now + timedelta(hours=1))
    # l'elenco generale non resta in cache per 30 giorni: si cerca di nuovo (gratuiti e tutti gli altri)
    assert found.calls == 2 and not out.fallback


def test_conditional_obligations_skip_when_pact_signed() -> None:
    due = {d.key for d in schedule([Support(kind="naspi", domanda=date(2026, 11, 1), psp=date(2026, 11, 10))],
                                   set(), date(2026, 11, 12))}
    assert "contatto_cpi" not in due and "convocazione_cpi" not in due and "did" in due


def test_negative_commute_values_are_rejected() -> None:
    from pydantic import ValidationError

    from searchjob.profiles.preferences import Preferences

    with pytest.raises(ValidationError):
        Preferences(fuel_price=-1)
