import pytest

from searchjob.profiles.dates import PartialDate, months_between, parse_it_date


@pytest.mark.parametrize(("text", "expected"), [
    ("03/2022", PartialDate(year=2022, month=3)),
    ("3/2022", PartialDate(year=2022, month=3)),
    ("2022-03", PartialDate(year=2022, month=3)),
    ("mar 2022", PartialDate(year=2022, month=3)),
    ("Mar. 2022", PartialDate(year=2022, month=3)),
    ("marzo 2022", PartialDate(year=2022, month=3)),
    ("Marzo 2022", PartialDate(year=2022, month=3)),
    ("15/03/2022", PartialDate(year=2022, month=3)),
    ("2022", PartialDate(year=2022)),
    ("ad oggi", PartialDate(ongoing=True)),
    ("In corso", PartialDate(ongoing=True)),
    ("presente", PartialDate(ongoing=True)),
])
def test_parse_it_date_variants(text: str, expected: PartialDate) -> None:
    assert parse_it_date(text) == expected


@pytest.mark.parametrize("text", ["", None, "boh", "13/2022"])
def test_parse_it_date_invalid_returns_none(text: str | None) -> None:
    assert parse_it_date(text) is None


def test_months_between() -> None:
    assert months_between(PartialDate(year=2021, month=8), PartialDate(year=2022, month=3)) == 7
