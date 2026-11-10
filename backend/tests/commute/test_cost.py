"""Costi del tragitto e netto reale (spec Tragitto reale §2, §6): preferenze tutte facoltative."""

import pytest

from searchjob.commute.routing import Route
from searchjob.commute.service import monthly_cost, real_net
from searchjob.jobs.models import JobPosting
from searchjob.jobs.salary import posting_net
from searchjob.profiles.preferences import Preferences

CAR = Route(km=18.0, minutes=25, estimate=False, mode="auto")


def test_car_cost_from_consumption_and_price() -> None:
    prefs = Preferences(commute_mode="auto", fuel_per_100km=6, fuel_price=1.90)
    assert monthly_cost(CAR, prefs) == pytest.approx(86.18, abs=0.01)  # 18 × 2 × 21 × 6/100 × 1,90
    prefs.tolls_parking_eur, prefs.work_days_month = 20, 20
    assert monthly_cost(CAR, prefs) == pytest.approx(18 * 2 * 20 * 0.06 * 1.9 + 20, abs=0.01)


def test_transit_bike_walk_and_empty_preferences() -> None:
    assert monthly_cost(Route(18, 50, True, "mezzi"), Preferences(transit_pass_eur=45)) == 45
    assert monthly_cost(Route(5, 20, False, "bici"), Preferences()) == 0
    assert monthly_cost(Route(1, 12, False, "piedi"), Preferences()) == 0
    assert monthly_cost(CAR, Preferences()) is None  # consumo o prezzo mancanti: «—» con l'invito
    assert monthly_cost(Route(18, 50, True, "mezzi"), Preferences()) is None


def test_real_net_and_posting_net() -> None:
    assert real_net(1500.0, 86.18) == pytest.approx(1413.82)
    assert real_net(1500.0, None) is None and real_net(None, 50.0) is None
    net = posting_net(JobPosting(title="Magazziniere", salary_min=27000, salary_unit="ral", comune="Bergamo"))
    assert net is not None and 1300 < net.value < 1800
    assert posting_net(JobPosting(title="Magazziniere")) is None


def test_preferences_without_commute_fields_still_load() -> None:
    prefs = Preferences.model_validate({})
    assert prefs.commute_mode is None and prefs.max_travel_minutes is None and prefs.work_days_month is None
