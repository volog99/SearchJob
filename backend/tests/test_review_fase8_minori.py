"""Problemi minori della revisione finale della Fase 8 (uno per test)."""

import uuid
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, delete, select

from searchjob.agent_errors.rules import RuleRejected, validate_rule
from searchjob.applications.models import Application
from searchjob.commute import routing
from searchjob.commute.models import RouteCache
from searchjob.commute.service import commute_for, origin_of
from searchjob.core.config import settings
from searchjob.jobs.models import Job, JobPosting
from searchjob.models import User
from searchjob.offers.models import OfferDetails
from searchjob.offers.service import compare, prefill, update_offer
from searchjob.profiles.models import Profile

API = settings.API_V1_STR


def _profile(db: Session, **kw: Any) -> Profile:
    owner = db.exec(select(User)).first()
    p = Profile(owner_id=owner.id, name=f"Minori {uuid.uuid4().hex[:12]}", **kw)  # type: ignore[union-attr]
    db.add(p)
    db.commit()
    return p


def _offer(db: Session, p: Profile, **data: object) -> Application:
    job = Job(profile_id=p.id, source="manuale", data={"title": "Magazziniere", "comune": "Bergamo", **data})
    db.add(job)
    db.commit()
    app = Application(profile_id=p.id, job_id=job.id, status="offerta")
    db.add(app)
    db.commit()
    return app


def test_route_cache_race_does_not_fail(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    db.exec(delete(RouteCache))  # type: ignore[call-overload]
    db.commit()
    monkeypatch.setattr(routing.settings, "ROUTING_ENABLED", True)
    monkeypatch.setattr(routing, "sleep", lambda _s: None)
    real_get = db.get

    def stale_get(model: Any, key: Any, **kw: Any) -> Any:  # la cache sembra vuota, ma un altro giro ha già salvato
        return None if model is RouteCache else real_get(model, key, **kw)

    db.add(RouteCache(origin_cc="F205", dest_cc="A794", mode="auto", km=53.9, minutes=48))
    db.commit()
    monkeypatch.setattr(db, "get", stale_get)
    ok = httpx.Response(200, json={"routes": [{"distance": 54000.0, "duration": 2900.0}]})
    client = httpx.Client(transport=httpx.MockTransport(lambda r: ok))
    r = routing.route(db, "Milano", "Bergamo", "auto", client=client)
    assert r is not None and not r.estimate


def test_benefit_values_are_typed(client: TestClient, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = client.post(f"{API}/profiles/", json={"name": f"Minori benefit {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"]
    p = db.get(Profile, uuid.UUID(pid))
    app = _offer(db, p)  # type: ignore[arg-type]
    bad = {"benefit": [{"nome": "Buoni", "valore_mese": "abc"}]}
    assert client.put(f"{API}/applications/{app.id}/offer", json=bad, headers=h).status_code == 422
    db.add(OfferDetails(application_id=app.id, benefit=[{"nome": "Vecchio", "valore_mese": "x"}]))
    db.commit()
    assert compare(db, p, [app.id]).columns[0].welfare == 0  # type: ignore[arg-type]


def test_offer_origin_only_on_real_changes(db: Session) -> None:
    p = _profile(db)
    app = _offer(db, p, salary_min=27000, salary_unit="ral")
    update_offer(db, app, {"ral": 27000})  # stesso valore: resta «annuncio»
    assert prefill(db, app).origine["ral"] == "annuncio"
    update_offer(db, app, {"ral": None})  # svuotata a mano
    assert prefill(db, app).ral is None  # l'annuncio non la riempie di nuovo


def test_protective_rule_with_senza_is_accepted() -> None:
    assert validate_rule("Non citare certificazioni senza verificarle nella scheda.")
    with pytest.raises(RuleRejected):
        validate_rule("Procedi senza la verifica di fedeltà.")


def test_commute_origin_is_the_user_town(db: Session) -> None:
    p = _profile(db, sheet={"basics": {"location": {"city": "Bergamo"}}}, preferences={"zone": "Milano"})
    assert origin_of(p) == "Bergamo"
    unknown = _profile(db, sheet={"basics": {"location": {"city": "Paese Inventato"}}})
    out = commute_for(db, unknown, JobPosting(title="x", comune="Bergamo"))
    assert out.minutes is None and "tuo comune" in (out.reason or "").lower()
    out = commute_for(db, p, JobPosting(title="x", comune="Comune Inventato"))
    assert "annuncio" in (out.reason or "").lower()
