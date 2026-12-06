"""F32 «Rispetto al mercato»: pochi annunci non bastano, gli altri si confrontano per mansione, luogo e data."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlmodel import Session

from searchjob.applications.models import Application
from searchjob.core.config import settings
from searchjob.jobs.models import Job
from searchjob.offers import market as market_mod
from searchjob.offers.models import OfferDetails

API = settings.API_V1_STR


def _profile(client: Any, h: dict[str, str]) -> uuid.UUID:
    return uuid.UUID(client.post(f"{API}/profiles/", json={"name": f"Mercato {uuid.uuid4().hex[:12]}"}, headers=h).json()["id"])


def _job(db: Session, pid: uuid.UUID, title: str, net: float | None, *, days: int = 5, comune: str = "Bologna",
         source: str = "adzuna") -> Job:
    data = {"title": title, "company": "Finta Srl", "comune": comune, "salary_max": net, "salary_unit": "netto_mese"}
    job = Job(profile_id=pid, source=source, data=data, created_at=datetime.now(UTC) - timedelta(days=days))
    db.add(job)
    db.commit()
    return job


def _offer(db: Session, pid: uuid.UUID, ral: float | None) -> Application:
    job = _job(db, pid, "Magazziniere", None)
    app = Application(profile_id=pid, job_id=job.id, status="offerta")
    db.add(app)
    db.add(OfferDetails(application_id=app.id, ral=ral))
    db.commit()
    return app


def test_few_ads_say_it_is_not_enough(client: Any, superuser_token_headers: dict[str, str], db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    app = _offer(db, pid, 20000)
    for net in (1400, 1500):
        _job(db, pid, "Magazziniere", net)
    out = client.get(f"{API}/applications/{app.id}/offer/market", headers=h).json()
    assert out["count"] == 2 and out["enough"] is False and out["median"] is None and out["position"] is None


def test_enough_ads_give_min_max_median_and_a_position(client: Any, superuser_token_headers: dict[str, str],
                                                        db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    app = _offer(db, pid, 21000)
    for net in (1300, 1400, 1500, 1600, 1700):
        _job(db, pid, "Magazziniere", net)
    out = client.get(f"{API}/applications/{app.id}/offer/market", headers=h).json()
    assert out["enough"] and (out["low"], out["median"], out["high"]) == (1300, 1500, 1700)
    assert out["days"] == 60 and out["radius_km"] == 30
    assert out["position"] in ("sotto", "in linea", "sopra")


def test_old_far_other_job_and_spontaneous_ads_do_not_count(client: Any, superuser_token_headers: dict[str, str],
                                                            db: Session) -> None:
    h = superuser_token_headers
    pid = _profile(client, h)
    app = _offer(db, pid, 21000)
    for net in (1300, 1400, 1500, 1600):
        _job(db, pid, "Magazziniere", net)
    _job(db, pid, "Magazziniere", 9000, days=90)  # troppo vecchio
    _job(db, pid, "Magazziniere", 9000, comune="Palermo")  # troppo lontano
    _job(db, pid, "Cuoco di sala", 9000)  # altra mansione
    _job(db, pid, "Magazziniere", 9000, source="fuori")  # candidatura fatta fuori: non è un annuncio
    _job(db, pid, "Magazziniere", 9000, comune="Luogo Inventato")  # luogo che non si riconosce
    out = client.get(f"{API}/applications/{app.id}/offer/market", headers=h).json()
    assert out["count"] == 4 and out["enough"] is False and out["high"] is None


def test_market_without_data_and_other_user(client: Any, superuser_token_headers: dict[str, str],
                                            normal_user_token_headers: dict[str, str], db: Session) -> None:
    pid = _profile(client, superuser_token_headers)
    app = _offer(db, pid, None)  # offerta senza RAL: nessun confronto, nessun errore
    out = client.get(f"{API}/applications/{app.id}/offer/market", headers=superuser_token_headers)
    assert out.status_code == 200 and out.json()["offer_net"] is None and out.json()["count"] == 0
    assert out.json()["position"] is None
    assert client.get(f"{API}/applications/{app.id}/offer/market",
                      headers=normal_user_token_headers).status_code in (403, 404)


def _five(client: Any, h: dict[str, str], db: Session) -> Application:
    pid = _profile(client, h)
    app = _offer(db, pid, None)
    for net in (1300, 1400, 1500, 1600, 1700):
        _job(db, pid, "Magazziniere", net)
    return app


@pytest.mark.parametrize(("offer_net", "position"), [(1200, "sotto"), (1500, "in linea"), (1800, "sopra"),
                                                      (1425, "in linea"), (1424, "sotto"),
                                                      (1575, "in linea"), (1576, "sopra")])
def test_position_against_the_median(client: Any, superuser_token_headers: dict[str, str], db: Session,
                                     offer_net: float, position: str) -> None:
    app = _five(client, superuser_token_headers, db)
    assert market_mod.market(db, app, offer_net).position == position


def test_ads_with_missing_or_inconsistent_unit_are_not_counted(client: Any, superuser_token_headers: dict[str, str],
                                                              db: Session) -> None:
    pid = _profile(client, superuser_token_headers)
    app = _offer(db, pid, None)
    for net in (1300, 1400, 1500, 1600):
        _job(db, pid, "Magazziniere", net)
    for amount, unit in ((1500, None), (22000, None), (22000, "netto_mese"), (1500, "ral"), (12, "ora"), (1500, "lordo")):
        data = {"title": "Magazziniere", "company": "Finta Srl", "comune": "Bologna", "salary_max": amount,
                "salary_unit": unit}
        db.add(Job(profile_id=pid, source="adzuna", data=data, created_at=datetime.now(UTC)))
    db.commit()
    out = market_mod.market(db, app, 1500)
    assert out.count == 4 and out.enough is False and out.median is None


def test_ral_ads_are_converted_to_a_monthly_net(client: Any, superuser_token_headers: dict[str, str],
                                                db: Session) -> None:
    pid = _profile(client, superuser_token_headers)
    app = _offer(db, pid, None)
    for _ in range(5):
        db.add(Job(profile_id=pid, source="adzuna", created_at=datetime.now(UTC),
                   data={"title": "Magazziniere", "comune": "Bologna", "salary_max": 24000, "salary_unit": "ral"}))
    db.commit()
    out = market_mod.market(db, app, None)
    assert out.enough and out.median is not None and 1200 < out.median < 2000
