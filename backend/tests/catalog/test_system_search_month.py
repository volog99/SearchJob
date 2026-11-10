"""Il tetto mensile di «Cerca con il sistema» conta il mese dell'ora italiana (inverno e estate)."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from searchjob.catalog import system_search

ROME = ZoneInfo("Europe/Rome")


def test_month_starts_at_midnight_in_rome_winter() -> None:
    now = datetime(2026, 12, 1, 0, 30, tzinfo=ROME)  # in UTC è ancora il 30 novembre
    assert system_search._month_start(now) == datetime(2026, 11, 30, 23, 0, tzinfo=UTC)


def test_month_starts_at_midnight_in_rome_summer() -> None:
    now = datetime(2026, 7, 15, 12, 0, tzinfo=UTC)
    assert system_search._month_start(now) == datetime(2026, 6, 30, 22, 0, tzinfo=UTC)
